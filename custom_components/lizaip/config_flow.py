"""Config flow for the lizaIP integration.

Handles Zeroconf discovery and WebSocket-based device onboarding.
"""
from __future__ import annotations

import asyncio
import copy
import logging
from collections.abc import Coroutine, Mapping
from typing import TYPE_CHECKING, Any, Final

# HA types its schemas as probatio; the tests stub voluptuous, which stays the runtime import.
if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import Event, callback
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.data_entry_flow import section
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import (
    DOMAIN,
    CONF_DEMO_MODE,
    CONF_DEMO_MODE_DWELL_TIME,
    CONF_DEMO_MODE_SWIPE_TIME,
    CONF_LANGUAGE,
    CONF_OPTIMISTIC_UPDATES,
    IR_ENTRY_ID,
    LANGUAGE_AUTO,
    SUPPORTED_LANGUAGES,
)
from .shared.slider_throttle import (
    CONF_SLIDER_MIN_INTERVAL_MS,
    DEFAULT_SLIDER_MIN_INTERVAL_MS,
    SLIDER_MIN_INTERVAL_MS_MAX,
)
from . import issues, provisioning
from .device.http import device_session, device_url
from .shared.logs import DeviceLogger, device_logger
from .shared.numbers import to_float
from .shared.variables_calc import CONF_VARIABLES_ENABLED, DEFAULT_VARIABLES_ENABLED
from .runtime import entry_connection, is_ir_entry
from .device.const import LIZAIP_AVAILABILITY_EVENT, MODEL
from .device.protocol import PROTOCOL_VERSION, device_id_from_mac
from .ir.device import SUBENTRY_TYPE
from .ir.flow import IrDeviceSubentryFlow

_LOGGER = logging.getLogger(__name__)


def discovered_device_id(service_name: str, properties: Mapping[str, Any]) -> str:
    """The ``device_id`` a discovered remote connects with.

    The remote names itself by MAC in the TXT ``device_id`` and, today, in the
    service instance name too. TXT wins: it is specified as the MAC, while the
    instance name is free to become something friendlier. Either spelling
    (``a4:cf:…`` or ``a4cf…``) yields the 12-hex form the remote puts in its
    WebSocket URL, so the entry and the connection always agree.
    """
    instance = service_name.split(".")[0]
    txt = device_id_from_mac(properties.get("device_id"))
    if txt is None:
        return device_id_from_mac(instance) or instance
    if (label := device_id_from_mac(instance)) is not None and label != txt:
        _LOGGER.warning(
            "Remote advertises as %s but its TXT record names %s; using %s",
            instance, properties.get("device_id"), txt,
        )
    return txt


def _warn_on_protocol_version(device_id: str, advertised: Any) -> None:
    """Note a remote whose advertised protocol differs from ours.

    Discovery still proceeds: the hello repeats the check once connected and
    raises the repair issue there.
    """
    try:
        version = int(advertised)
    except (TypeError, ValueError):
        return
    if version != PROTOCOL_VERSION:
        _LOGGER.warning(
            "Discovered remote %s speaks protocol version %s, Home Assistant "
            "speaks %s; some features may not work until both are updated",
            device_id, version, PROTOCOL_VERSION,
        )


class LizaIPConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle discovery and onboarding for lizaIP devices."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> LizaIPOptionsFlowHandler:
        """Return the options flow handler."""
        return LizaIPOptionsFlowHandler()

    @classmethod
    @callback
    def async_supports_options_flow(cls, config_entry: config_entries.ConfigEntry) -> bool:
        return not is_ir_entry(config_entry)

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: config_entries.ConfigEntry,
    ) -> dict[str, type[config_entries.ConfigSubentryFlow]]:
        """IR devices live on the IR devices entry only."""
        return {SUBENTRY_TYPE: IrDeviceSubentryFlow} if is_ir_entry(config_entry) else {}

    # Seconds an advertising device aimed at a stale address gets to connect
    # on its own before its Home Assistant address is re-pushed.
    _RECONNECT_GRACE = 30

    # Fallback when GET /api/info is unreachable: capabilities only. The
    # device's identity and version are never invented — they come from
    # zeroconf now and from the remote's hello once it connects.
    _FALLBACK_DEVICE_INFO: dict[str, Any] = {
        "capabilities": {
            "buttons_per_page": 12,
            "static_buttons": [
                "button_power",
                "button_volume_up",
                "button_volume_down",
                "button_back",
                "button_voice",
            ],
            "sliders": ["slider_page", "slider_volume"],
            "max_image_size": 32768,
        },
    }

    def __init__(self) -> None:
        super().__init__()
        self.discovered_ip: str | None = None
        self.discovered_ips: list[str] = []
        self.discovered_port: int | None = None
        self.device_name = MODEL
        self.sw_version: str | None = None
        self.device_info: dict[str, Any] | None = None


    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        ipv4 = [str(ip) for ip in discovery_info.ip_addresses if ip.version == 4]
        self.discovered_ip = ipv4[0] if ipv4 else None
        self.discovered_ips = ipv4
        self.discovered_port = discovery_info.port or None

        properties = discovery_info.properties or {}
        firmware_name = properties.get("name")
        self.sw_version = properties.get("version")

        unique_id = discovered_device_id(discovery_info.name, properties)
        _warn_on_protocol_version(unique_id, properties.get("protocol_version"))
        await self.async_set_unique_id(unique_id)

        existing = next(
            (e for e in self._async_current_entries() if e.unique_id == unique_id), None
        )
        if existing is not None:
            return await self._async_handle_known_zeroconf(existing, unique_id)

        self._abort_if_unique_id_configured(updates={"sw_version": self.sw_version})

        if await self._async_claimed_elsewhere(self.discovered_ips):
            self._log_for(unique_id).info(
                "Device is already provisioned to another Home Assistant — "
                "not offering it",
            )
            return self.async_abort(reason="already_provisioned_elsewhere")

        # Fetch full device info (capabilities, version) per PROTOCOL.md section 2
        self.device_info = await self._fetch_device_info(self.discovered_ips)

        self.device_name = f"{MODEL} ({firmware_name})" if firmware_name else f"{MODEL} {self.discovered_ip}"
        self.context["title_placeholders"] = {"name": self.device_name}
        return await self.async_step_confirm()

    async def _async_handle_known_zeroconf(
        self, existing: config_entries.ConfigEntry, unique_id: str,
    ) -> ConfigFlowResult:
        """Update discovery metadata and re-provision a known remote if needed."""
        self._update_from_discovery(existing)
        if self.discovered_ips:
            log = self._log_for(unique_id)
            cfg = await self._async_read_ha_config(self.discovered_ips)
            stored_host = (
                str(cfg.get("ha_hostname") or "").strip() if cfg else ""
            )
            if cfg is None:
                # Not rounded down to "fine". A device we could not ask is
                # exactly the one that may be sitting there unprovisioned,
                # and saying nothing is how it stays that way.
                log.warning(
                    "Could not read the Home Assistant address from the "
                    "known device at %s — leaving it alone rather than "
                    "re-provisioning a device that may not need it",
                    self.discovered_ips,
                )
            elif not stored_host:
                log.info(
                    "Known device has no Home Assistant address "
                    "(factory reset?) — re-provisioning",
                )
                self._spawn_provisioning(
                    self._try_reprovision(self.discovered_ips),
                    what="factory_reset",
                )
            elif await self._async_address_is_stale(cfg, unique_id):
                self._spawn_provisioning(
                    self._reprovision_unless_it_connects(
                        unique_id, self.discovered_ips, cfg
                    ),
                    what="stale_address",
                )
            else:
                log.debug(
                    "Re-discovery of a known device, already provisioned "
                    "— skipping re-provision",
                )
        return self.async_abort(reason="already_configured")

    @property
    def _device_port(self) -> int:
        """The port the remote advertised over mDNS, else the HTTP default."""
        return self.discovered_port or provisioning.DEVICE_HTTP_PORT

    async def _fetch_device_info(self, device_ips: list[str]) -> dict[str, Any] | None:
        """Call GET /api/info on the device's advertised management port.

        Falls back to a hardcoded default if the device is unreachable.
        """
        session = device_session(self.hass)
        port = self._device_port
        for device_ip in device_ips:
            url = device_url(device_ip, port, "/api/info")
            try:
                async with session.get(url, timeout=provisioning.PROVISION_TIMEOUT) as resp:
                    if resp.status == 200:
                        info: dict[str, Any] = await resp.json(content_type=None)
                        _LOGGER.info(
                            "Device info from %s:%d: id=%s version=%s",
                            device_ip, port,
                            info.get("device_id"), info.get("version"),
                        )
                        return info
            except Exception as err:
                _LOGGER.debug("GET %s failed: %s", url, err)
        _LOGGER.error(
            "Could not reach GET /api/info on any IP %s (port %d) — using fallback capabilities",
            device_ips, port,
        )
        return copy.deepcopy(self._FALLBACK_DEVICE_INFO)

    async def _async_read_ha_config(self, device_ips: list[str]) -> dict[str, Any] | None:
        """What Home Assistant the device is currently set to reach.

        See :func:`provisioning.async_read_ha_config`; this flow asks over the
        addresses mDNS advertised for the device.
        """
        return await provisioning.async_read_ha_config(
            self.hass, device_ips, self._device_port
        )

    async def _async_claimed_elsewhere(self, device_ips: list[str]) -> bool:
        """Whether the device is already aimed at a different Home Assistant.

        The firmware refuses a different ``ha_hostname`` until a factory reset
        (see provisioning), so such a device cannot be added here. A device we
        cannot ask is still offered: unreachable is not the same as claimed.
        """
        if not device_ips:
            return False
        cfg = await self._async_read_ha_config(device_ips)
        stored_host = str(cfg.get("ha_hostname") or "").strip() if cfg else ""
        if not stored_host:
            return False
        wanted_host, _ = await self._async_ha_address()
        return stored_host.rstrip(".").casefold() != wanted_host.rstrip(".").casefold()

    # ------------------------------------------------------------------
    # HA address resolution — what we send to the device
    # ------------------------------------------------------------------

    async def _async_ha_address(self) -> tuple[str, int]:
        return await provisioning.async_ha_address(self.hass)

    async def _async_address_is_stale(self, cfg: dict[str, Any], unique_id: str) -> bool:
        """Whether the device is aimed somewhere we would no longer send it.

        A stored address that no longer matches is not by itself a reason to
        act. The device builds its connection as
        ``wss://<ha_hostname>:<ha_port>/api/lizaip/ws``, so a device that *is*
        connected has proved the values it holds -- whatever we would compute
        now, those work, and re-provisioning would take away a working
        connection to try a theory. A changed external URL is the everyday way
        that happens.

        The case worth repairing is the opposite one: the values are wrong, the
        device cannot get through, and nothing notices because ``ha_hostname``
        is merely non-empty -- after a change of Home Assistant's port, say.
        Such a device is not connected and falls back to advertising, so an
        advertisement from a known device is the cue to look.

        A connection state that cannot be read yet (discovery can run before
        the entry has loaded) is not taken as an answer either way: this says
        stale, and :meth:`_reprovision_unless_it_connects` gives the device a
        moment to show it is getting through before anything is pushed.
        """
        stored_host = str(cfg.get("ha_hostname") or "").strip()
        wanted_host, wanted_port = await self._async_ha_address()

        # DNS names are case-insensitive, and a trailing dot is the same name.
        same_host = (
            stored_host.rstrip(".").casefold() == wanted_host.rstrip(".").casefold()
        )

        # A port that is absent or unreadable cannot establish a mismatch: the
        # firmware simply may not report one, and inventing a disagreement out
        # of a missing value would re-provision on every discovery.
        try:
            stored_port: int | None = int(cfg["ha_port"])
        except (KeyError, TypeError, ValueError):
            stored_port = None
        same_port = stored_port is None or stored_port == wanted_port

        if same_host and same_port:
            return False

        stored = f"{stored_host}:{stored_port if stored_port is not None else '?'}"
        wanted = f"{wanted_host}:{wanted_port}"

        log = self._log_for(unique_id)
        if self._device_connected(unique_id):
            log.debug(
                "Device is aimed at %s and we would send %s, but it is "
                "connected — leaving the working address alone",
                stored, wanted,
            )
            return False

        log.info(
            "Device is aimed at %s, which is not where this Home Assistant "
            "is (%s), and it is not connected — re-provisioning unless it "
            "connects within %ss",
            stored, wanted, self._RECONNECT_GRACE,
        )
        return True

    def _log_for(self, unique_id: str | None) -> DeviceLogger:
        """A logger naming the paired remote behind *unique_id*, if there is one."""
        entry = next(
            (e for e in self._async_current_entries() if e.unique_id == unique_id),
            None,
        )
        return device_logger(_LOGGER, entry)

    def _update_from_discovery(self, entry: config_entries.ConfigEntry) -> None:
        """Store the firmware version and HTTP port a known remote now advertises."""
        updates = {
            key: value
            for key, value in (
                ("sw_version", self.sw_version), ("device_port", self.discovered_port),
            )
            if value
        }
        if not self.hass.config_entries.async_update_entry(
            entry, data={**entry.data, **updates}
        ):
            return
        if "sw_version" in updates:
            dev_reg = dr.async_get(self.hass)
            device = dev_reg.async_get_device_by_identifier(
                (DOMAIN, entry.entry_id), entry.entry_id
            )
            if device:
                dev_reg.async_update_device(device.id, sw_version=self.sw_version)

    def _device_connected(self, unique_id: str) -> bool | None:
        """The device's WebSocket state, or ``None`` before its entry loaded."""
        for entry in self._async_current_entries():
            if entry.unique_id == unique_id:
                connected = getattr(entry_connection(entry), "connected", None)
                return connected if isinstance(connected, bool) else None
        return None

    async def _reprovision_unless_it_connects(
        self, unique_id: str, device_ips: list[str], held: dict[str, Any] | None = None
    ) -> None:
        """Push the address to an advertising device that is not getting through.

        The firmware advertises while connected too, and right after a restart
        of Home Assistant a device whose address is still good is usually back
        within seconds -- often before its entry has even loaded. Waiting that
        out keeps a working address from being replaced by a theory.
        """
        if await self._connects_within_grace(unique_id):
            self._log_for(unique_id).info(
                "Device connected on its own — leaving its address alone",
            )
            return
        outcome = await self._try_reprovision(device_ips)
        if outcome is not provisioning.ProvisionOutcome.CONFLICT:
            return
        # The firmware keeps a hostname until it is factory-reset, so this
        # remote cannot be repaired from here; tell the user how to.
        entry = next(
            (e for e in self._async_current_entries() if e.unique_id == unique_id),
            None,
        )
        if entry is None:
            return
        held = held or {}
        wanted_host, wanted_port = await self._async_ha_address()
        issues.async_raise(
            self.hass, entry, issues.ADDRESS_LOCKED,
            held=f"{held.get('ha_hostname') or '?'}:{held.get('ha_port') or '?'}",
            wanted=f"{wanted_host}:{wanted_port}",
        )

    def _availability_matches(self, event: Event[dict[str, Any]], unique_id: str) -> bool:
        """Whether an availability event says *this* device just connected."""
        if not event.data.get("connected"):
            return False
        entry = self.hass.config_entries.async_get_entry(event.data.get("entry_id", ""))
        return entry is not None and entry.unique_id == unique_id

    async def _connects_within_grace(self, unique_id: str) -> bool:
        """Whether the device connects within ``_RECONNECT_GRACE`` seconds.

        Woken by the device's availability event rather than by looking every
        second; the check up front covers a device that is already back.
        """
        if self._device_connected(unique_id):
            return True
        connected = asyncio.Event()

        @callback
        def _on_availability(event: Event[dict[str, Any]]) -> None:
            if self._availability_matches(event, unique_id):
                connected.set()

        unsub = self.hass.bus.async_listen(LIZAIP_AVAILABILITY_EVENT, _on_availability)
        try:
            await asyncio.wait_for(connected.wait(), self._RECONNECT_GRACE)
        except TimeoutError:
            return False
        finally:
            unsub()
        return True

    # ------------------------------------------------------------------
    # Provisioning — POST /api/config/ha on the device
    # ------------------------------------------------------------------

    async def _try_reprovision(
        self, device_ips: list[str]
    ) -> provisioning.ProvisionOutcome:
        """Push HA's address to the device so it can open its WebSocket.

        Needs a port from the mDNS SRV record: without one there is no evidence
        the device even has its HTTP management API up, and the device's own
        announcement is the only thing that can say so here.

        Returns whether an address accepted it.
        """
        if not self.discovered_port:
            _LOGGER.debug("No device port known — skipping provisioning")
            return provisioning.ProvisionOutcome.FAILED

        return await provisioning.async_provision(
            self.hass, device_ips, self._device_port
        )

    def _spawn_provisioning(self, coro: Coroutine[Any, Any, Any], *, what: str) -> None:
        """Run a background re-provision, reporting whatever it raises.

        The discovery steps abort straight afterwards, so there is nobody left
        to await these. Without a wrapper a failure here is invisible: the task
        dies, nothing is logged, and the device quietly never connects.
        """

        async def _guarded() -> None:
            try:
                await coro
            except asyncio.CancelledError:
                raise
            except Exception:
                _LOGGER.exception("Background re-provisioning failed (%s)", what)

        self.hass.async_create_background_task(
            _guarded(), name=f"lizaip_reprovision_{what}"
        )

    # ------------------------------------------------------------------
    # Other config flow steps
    # ------------------------------------------------------------------

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            if self.discovered_ips:
                # Awaited, not fired and forgotten: this is the one moment the
                # user is watching, and `async_provision` is already bounded to
                # `PROVISION_TIMEOUT` per address. Setup used to be able to
                # "succeed" while the device was never told where HA lives.
                if not await self._try_reprovision(self.discovered_ips):
                    _LOGGER.warning(
                        "Could not hand Home Assistant's address to the device at %s. "
                        "The entry was created, but the remote may not connect until "
                        "it is provisioned — power-cycle it or re-run discovery.",
                        self.discovered_ips,
                    )

            # Build entry data with device info from GET /api/info
            data: dict[str, Any] = {"sw_version": self.sw_version}
            if self.discovered_port:
                data["device_port"] = self.discovered_port
            if self.device_info:
                data["capabilities"] = self.device_info.get("capabilities")
                for key in ("device_id", "protocol_version"):
                    if self.device_info.get(key) is not None:
                        data[key] = self.device_info[key]
                if self.device_info.get("version"):
                    data["sw_version"] = self.device_info["version"]

            return self.async_create_entry(
                title=(self.device_name or "").strip() or "lizaIP",
                data=data,
                # Stored, not left to the reader: an entry with nothing stored
                # is one from before the switch, which keeps variables on.
                options={CONF_VARIABLES_ENABLED: DEFAULT_VARIABLES_ENABLED},
            )

        return self.async_show_form(
            step_id="confirm",
            description_placeholders={"name": self.device_name},
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_abort(reason="discovery_only")

    async def async_step_system(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The IR devices entry, created with the first remote."""
        await self.async_set_unique_id(IR_ENTRY_ID)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title="IR devices", data={})

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Allow reconfiguring the device name."""
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        assert entry is not None  # the step is only opened from an existing entry
        if user_input is not None:
            new_title = (user_input.get("name") or "").strip() or (entry.title or "").strip() or "lizaIP"
            # Deliberately the non-reloading variant: this step only renames the
            # entry, and `_options_updated` already pushes changes to the device.
            # Reloading here would be a second, redundant reload source, which
            # HA rejects outright from 2026.12 when an update listener exists.
            return self.async_update_and_abort(
                entry,
                title=new_title,
            )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema({
                vol.Required("name", default=entry.title): str,
            }),
        )


#: Collapsible groups on the options form. The keys name the section in the
#: schema *and* in ``strings.json`` (``options.step.init.sections.<key>``), and
#: they must not collide with a field name — ``demo_mode`` is already a boolean
#: on the form, so its section is ``demo``.
SECTION_DEMO: Final = "demo"
SECTION_SLIDERS: Final = "sliders"


class LizaIPOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle lizaIP options.

    One page. The settings people actually change — optimistic updates, the
    remote's language — are at the top, and the two groups that are set once
    and then left alone sit below them in collapsed sections, each behind a
    disclosure arrow. The icon fill step is still an entry option, but it is
    edited in the panel's gear tab (``lizaip_config/set_icon_options``), next to
    the preview it changes; merging on save leaves it untouched here.

    Sections rather than subpages: Home Assistant will happily render a menu of
    links (``async_show_menu``), but a menu is a page of its own and cannot
    carry fields, so the everyday settings would move a click away. A section
    gives the same "expand to see more" affordance while keeping one form and
    one save — and it removes the navigation field that previously had to be
    stripped out of the answers by hand.
    """

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Show and save the whole options form."""
        if user_input is not None:
            # Sections come back nested, one dict per section, while the
            # options are flat — and stay flat, because everything that reads
            # them (`entry.options.get(CONF_DEMO_MODE)`, the slider throttle)
            # predates the sections and has no reason to know about them.
            flat = {k: v for k, v in user_input.items() if k not in _SECTIONS}
            for name in _SECTIONS:
                flat.update(user_input.get(name) or {})

            # Merged rather than replacing: `async_update_entry` writes the
            # options wholesale, so a key absent from this form — one added by
            # a later version, or dropped from the schema — would be erased
            # rather than left alone.
            self.hass.config_entries.async_update_entry(
                self.config_entry,
                options={**self.config_entry.options, **flat},
            )
            # `async_create_entry` would leave the dialog on an extra "Success"
            # page the user has to dismiss.
            return self.async_abort(reason="options_saved")

        options = self.config_entry.options
        current = options.get(CONF_OPTIMISTIC_UPDATES, True)
        # `auto` and not the user's own language: this is the language the
        # *remote* prints, and the default has to be what every device did
        # before the option existed — follow Home Assistant.
        current_lang = options.get(CONF_LANGUAGE, LANGUAGE_AUTO)
        if current_lang not in (LANGUAGE_AUTO, *SUPPORTED_LANGUAGES):
            # A language dropped from SUPPORTED_LANGUAGES would otherwise make
            # the form refuse to open on a value it cannot render.
            current_lang = LANGUAGE_AUTO

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Optional(
                    CONF_OPTIMISTIC_UPDATES,
                    default=current,
                ): bool,
                vol.Optional(
                    CONF_LANGUAGE,
                    default=current_lang,
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(value=value, label=value)
                            for value in (LANGUAGE_AUTO, *SUPPORTED_LANGUAGES)
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                        # The option names are translated from
                        # `selector.language.options` in
                        # strings.json rather than spelled out here.
                        translation_key=CONF_LANGUAGE,
                    )
                ),
                vol.Required(SECTION_DEMO): section(
                    self._demo_schema(options),
                    # Collapsed: demo mode is a showroom feature, so on almost
                    # every install this section is noise.
                    {"collapsed": True},
                ),
                vol.Required(SECTION_SLIDERS): section(
                    self._slider_schema(options),
                    {"collapsed": True},
                ),
            }),
        )

    @staticmethod
    def _demo_schema(options: Mapping[str, Any]) -> vol.Schema:
        """Demo mode and its timings, pushed to the device on save."""
        return vol.Schema({
            vol.Optional(
                CONF_DEMO_MODE,
                default=options.get(CONF_DEMO_MODE, False),
            ): bool,
            # None rather than a number, so saving without touching them leaves
            # the device's own timings alone.
            vol.Optional(
                CONF_DEMO_MODE_DWELL_TIME,
                default=to_float(options.get(CONF_DEMO_MODE_DWELL_TIME)),
            ): vol.Any(None, vol.Coerce(float)),
            vol.Optional(
                CONF_DEMO_MODE_SWIPE_TIME,
                default=to_float(options.get(CONF_DEMO_MODE_SWIPE_TIME)),
            ): vol.Any(None, vol.Coerce(float)),
        })

    @staticmethod
    def _slider_schema(options: Mapping[str, Any]) -> vol.Schema:
        """How much of a slider's event stream is acted on.

        A slider reports continuously while touched and the protocol has no way
        to ask the device for less, so this limit thins the stream host-side.
        """
        return vol.Schema({
            # A slider rather than a box: the setting is judged by how the drag
            # feels, and has no value worth typing exactly.
            vol.Optional(
                CONF_SLIDER_MIN_INTERVAL_MS,
                default=options.get(
                    CONF_SLIDER_MIN_INTERVAL_MS, DEFAULT_SLIDER_MIN_INTERVAL_MS,
                ),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0,
                    max=SLIDER_MIN_INTERVAL_MS_MAX,
                    step=50,
                    unit_of_measurement="ms",
                    mode=NumberSelectorMode.SLIDER,
                )
            ),
        })


_SECTIONS: Final = (SECTION_DEMO, SECTION_SLIDERS)
