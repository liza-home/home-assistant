"""The lizaIP integration.

Single installable integration that manages:
  - Device WebSocket connections (device/ sub-package)
  - Config panel and device sync (config/ sub-package)
  - Image server loaded as imgserv/ sub-package
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Coroutine
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_CORE_CONFIG_UPDATE, Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
)
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC
from homeassistant.helpers.network import get_url
from homeassistant.helpers.typing import ConfigType

from .device import (
    LizaIPConnection,
    LizaIPWebSocketView,
    MANUFACTURER,
    MODEL,
    MODEL_ID,
    WS_PATH,
    async_register_services,
)
from . import action_controller, issues
from .device.reset_recovery import async_setup_reset_recovery
from .const import (
    CONF_DEMO_MODE,
    CONF_DEMO_MODE_DWELL_TIME,
    CONF_DEMO_MODE_SWIPE_TIME,
    DOMAIN,
)
from .config.panel import async_setup_panel, async_setup_config_entry, async_unload_config_entry
from .config.store import LizaRemoteStore
from .config.restore import async_setup_config_restore
from .config.diagnostics_bundle import async_setup_diagnostics_bundle
from .config.entity_rename import async_setup_entity_rename
from .config.page_limit import CONF_MAX_PAGES, CONF_MAX_PAGES_ENABLED
from .config.page_templates.refresh import async_register_service as async_register_refresh_service
from .imgserv import async_setup_imgserv
from .ir.entry import async_ensure_ir_entry, async_setup_ir_entry
from .shared.logs import DeviceLogger, device_logger
from .shared.numbers import to_float
from .data import LizaIPConfigEntry, LizaIPRuntimeData
from .runtime import (
    entry_connection,
    entry_panel,
    find_store,
    get_store,
    install_store,
    is_ir_entry,
    panel_language,
    renamed_device,
)
from .shared.i18n import set_default_language

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.EVENT,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.UPDATE,
]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """One-time setup: register WS endpoint, services, panel, and load imgserv."""
    # WebSocket endpoint for devices
    hass.http.register_view(LizaIPWebSocketView())
    async_register_services(hass)
    async_register_refresh_service(hass)
    _LOGGER.info("Registered lizaIP WebSocket endpoint at %s", WS_PATH)

    # Action dispatch — single source of truth for button-press → action execution
    action_controller.setup(hass)

    # A `{translate: …}` drawn for no remote in particular -- a panel preview --
    # is in the panel's language, or Home Assistant's.
    set_default_language(lambda: panel_language(hass) or hass.config.language)

    # Config panel (sidebar + WS commands)
    await async_setup_panel(hass)

    # Where a built support bundle is collected from by the browser.
    async_setup_diagnostics_bundle(hass)

    # And where a downloaded configuration is posted back to.
    async_setup_config_restore(hass)

    # A renamed entity keeps working: the stored pages follow the new id.
    # The store is made here rather than in the first entry's setup, because
    # the rename has to reach a remote that is disabled and never loaded one.
    install_store(hass, LizaRemoteStore(hass))
    async_setup_entity_rename(hass)

    # And a renamed remote is called the same thing on both of its pages.
    _async_setup_name_sync(hass)

    # A factory-reset remote that still has an entry is provisioned again.
    await async_setup_reset_recovery(hass)

    # Image server (MDI/logo/text rendering)
    await async_setup_imgserv(hass)

    # User templates outside the integration survive updates.
    from .config.page_templates import set_user_templates_dir
    from .config.page_templates.catalog import preload_templates
    set_user_templates_dir(
        hass.config.path("lizaip", "templates"),
        hass.config.path("www", "templates"),
    )
    await hass.async_add_executor_job(preload_templates)

    # Themes, read the same way and from the same two places fonts are: the
    # ones shipped with the integration and the user's own. Module state,
    # because imgserv resolves a `theme=` while drawing and has no `hass`.
    from .shared.theme import load_themes, set_themes, user_themes_dir
    themes_dir = user_themes_dir(hass)
    set_themes(await hass.async_add_executor_job(load_themes, themes_dir))

    # Tools for AI assistants: offered to conversation agents and, through
    # Home Assistant's MCP Server, to MCP clients. Once per run, like the panel.
    from .llm_api import async_register_llm_api
    try:
        async_register_llm_api(hass)
    except Exception:
        _LOGGER.exception("Could not offer lizaIP's tools to AI assistants")

    _async_load_devel(hass)

    return True


#: The developer tools, a separate integration that is not part of a release.
DEVEL_DOMAIN = "lizaip_devel"


@callback
def _async_load_devel(hass: HomeAssistant) -> None:
    """Set up ``lizaip_devel`` alongside lizaIP when it is installed.

    Installing the folder is what turns the Devel tab on, and removing it
    turns it off. Started, not awaited -- it depends on lizaIP, and waiting
    for it here would wait for this very setup to finish.
    """
    from homeassistant.loader import IntegrationNotFound, async_get_integration
    from homeassistant.setup import async_setup_component

    async def _load() -> None:
        try:
            await async_get_integration(hass, DEVEL_DOMAIN)
        except IntegrationNotFound:
            return
        if not await async_setup_component(hass, DEVEL_DOMAIN, {}):
            _LOGGER.warning("%s is installed but could not be set up", DEVEL_DOMAIN)

    hass.async_create_task(_load(), f"lizaip load {DEVEL_DOMAIN}")


def _register_device(hass: HomeAssistant, entry: LizaIPConfigEntry) -> dr.DeviceEntry:
    """Create or update the HA device registry entry and its configuration URL."""
    mac: str | None = entry.data.get("device_id")  # stored as MAC string, e.g. "AA:BB:CC:DD:EE:FF"

    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        # Physical MAC address — enables HA to correlate this with other
        # integrations that discover the same hardware.
        connections={(CONNECTION_NETWORK_MAC, mac)} if mac else set(),
        name=entry.title,
        manufacturer=MANUFACTURER,
        model=MODEL,
        # Hardware product SKU (identifies the exact variant on the ruwido
        # product line; matches the firmware release channel). The device's own
        # answer once a handshake has reported one, and the shipped default
        # until then — the same value the config panel picks a blueprint by, so
        # the registry and the drawn remote cannot disagree.
        model_id=entry.data.get("model_id") or MODEL_ID,
        # Firmware version installed on the device (kept up-to-date via hello).
        sw_version=entry.data.get("sw_version"),
        # Hardware revision is not yet exposed by the device protocol;
        # populated once the device reports it.
        hw_version=entry.data.get("hw_version"),
    )

    # A remote renamed on its device page before this sync existed, or while
    # its entry was unloaded, still has the two names apart. Settle them once.
    _follow_device_name(hass, device, entry)

    # Add a "Visit" link on the device page pointing to the config panel.
    # Must be an absolute URL — HA rejects relative paths.
    #
    # It lands on the panel's default tab, Buttons: HA gives an integration
    # only this one hook on the device page, so the destination has to be the
    # one that suits arriving without a stated intent, and that is the remote's
    # configuration rather than a troubleshooting tool.
    #
    # The entry id is a path segment rather than a query parameter: the panel
    # routes on its path now, so `?entry_id=` would be rewritten into this form
    # the moment it rendered. The query form is still understood.
    #
    # The short device id is preferred because it is the hex the panel shows in
    # its toolbar, so a user reading this link can tell which remote it opens
    # where a 26 character ULID tells them nothing. Either spelling resolves.
    try:
        ha_base = get_url(hass, prefer_external=False)
        slug = entry.unique_id or entry.data.get("device_id") or entry.entry_id
        config_url = f"{ha_base}/lizaip/{slug}"
        dr.async_get(hass).async_update_device(
            device.id, configuration_url=config_url
        )
    except Exception:
        # Non-critical: without it the device page simply has no "Configure"
        # link, and the panel is still reachable from the sidebar. Logged
        # rather than passed over, because an instance with no reachable URL
        # at all is worth knowing about when something else goes wrong later.
        _LOGGER.debug(
            "No configuration URL for %s; the device page will have no link to the panel",
            entry.entry_id, exc_info=True,
        )

    return device


async def async_setup_entry(hass: HomeAssistant, entry: LizaIPConfigEntry) -> bool:
    """Set up one lizaIP device, or the IR devices, from a config entry."""
    if is_ir_entry(entry):
        return await async_setup_ir_entry(hass, entry)

    device = _register_device(hass, entry)

    connection = LizaIPConnection(hass, entry, device.id)
    # A setup that failed part-way is never unloaded, so its panel state is
    # carried over for the config side's setup to close (`add_panel_entry`).
    entry.runtime_data = LizaIPRuntimeData(connection, panel=entry_panel(entry))

    # The registry entry created above carries the model this integration last
    # saw. Keeping it current is `_persist_hello_facts`' job rather than a
    # listener's: the device may open the handshake itself, and that path is
    # answered in place without firing the hello event.

    # The shared store, installed by `async_setup` (lazy-loading per device).
    store = get_store(hass)

    # Ensure a default storage file exists for this device (with all button slots)
    await store.async_ensure_default(device.id)

    # Set up config-panel listeners (state tracking, device sync)
    await async_setup_config_entry(hass, entry)

    # Re-push the whole page when the options change. `optimistic_updates` is
    # read live and needs nothing, but the language is baked into every label
    # at sync time: without this a user picks Italian, sees nothing happen, and
    # the remote keeps its old words until the next restart or config save.
    #
    # A targeted resync rather than `async_reload`: the labels are the only
    # thing an option can change on the device, and reloading would drop the
    # websocket connection to a remote that is working fine.
    entry.async_on_unload(entry.add_update_listener(_options_listener(device.id, entry)))
    _watch_server_language(hass, entry)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _watch_queue_targets(hass, entry)
    async_ensure_ir_entry(hass)
    return True


_PANEL_ONLY_OPTIONS = frozenset({CONF_MAX_PAGES, CONF_MAX_PAGES_ENABLED})


class _OptionsTracker:
    """Remember the last options, title and demo settings acted on for one entry."""

    def __init__(self, device_id: str, entry: LizaIPConfigEntry) -> None:
        self._device_id = device_id
        self._last_demo_mode = bool(entry.options.get(CONF_DEMO_MODE, False))
        self._last_demo_dwell = to_float(entry.options.get(CONF_DEMO_MODE_DWELL_TIME))
        self._last_demo_swipe = to_float(entry.options.get(CONF_DEMO_MODE_SWIPE_TIME))
        self._last_title = entry.title
        self._last_options = dict(entry.options)

    async def _async_apply_demo_mode(
        self, updated: LizaIPConfigEntry, log: DeviceLogger,
    ) -> None:
        demo_mode = bool(updated.options.get(CONF_DEMO_MODE, False))
        demo_dwell = to_float(updated.options.get(CONF_DEMO_MODE_DWELL_TIME))
        demo_swipe = to_float(updated.options.get(CONF_DEMO_MODE_SWIPE_TIME))
        demo_dwell_cmp = demo_dwell if demo_mode else None
        demo_swipe_cmp = demo_swipe if demo_mode else None

        if (
            demo_mode == self._last_demo_mode
            and demo_dwell_cmp == (self._last_demo_dwell if self._last_demo_mode else None)
            and demo_swipe_cmp == (self._last_demo_swipe if self._last_demo_mode else None)
        ):
            return

        try:
            await updated.runtime_data.connection.set_demo_mode(
                demo_mode,
                dwell_time=demo_dwell if demo_mode else None,
                swipe_time=demo_swipe if demo_mode else None,
            )
        except Exception:
            # Never block options saves when the device is offline.
            # Keep the previous marker so a later save retries automatically.
            log.debug(
                "DemoMode apply failed; will retry on next options save",
                exc_info=True,
            )
        else:
            self._last_demo_mode = demo_mode
            self._last_demo_dwell = demo_dwell
            self._last_demo_swipe = demo_swipe

    async def async_updated(self, hass: HomeAssistant, updated: LizaIPConfigEntry) -> None:
        from .config.device_sync import sync_config_to_device

        log = device_logger(_LOGGER, updated)

        if updated.title != self._last_title:
            self._last_title = updated.title
            _follow_entry_title(hass, self._device_id, updated.title)
        # A rename alone changes nothing the remote is sent: its own name is on
        # no page. Data-only writes (hello facts, zeroconf versions) land here
        # too, and the hello that caused them already syncs.
        if dict(updated.options) == self._last_options:
            return
        changed = {
            key for key in {*updated.options, *self._last_options}
            if updated.options.get(key) != self._last_options.get(key)
        }
        self._last_options = dict(updated.options)
        # The page limit is the panel's business; nothing on the remote changes.
        if changed <= _PANEL_ONLY_OPTIONS:
            return

        await self._async_apply_demo_mode(updated, log)

        try:
            await sync_config_to_device(hass, updated)
        except Exception:
            # A device that is offline right now simply gets the new wording on
            # its next ordinary sync. Never let it fail the options save.
            log.debug(
                "Options resync failed; labels follow on next sync", exc_info=True,
            )


def _options_listener(
    device_id: str, entry: LizaIPConfigEntry,
) -> Callable[[HomeAssistant, LizaIPConfigEntry], Coroutine[Any, Any, None]]:
    """The entry's update listener: apply what changed, and only that.

    Remembers the last options, title and demo settings it acted on, so each
    update is compared with what the remote already has.
    """
    return _OptionsTracker(device_id, entry).async_updated


def _follow_entry_title(hass: HomeAssistant, device_id: str, title: str) -> None:
    """Carry an entry rename through to the device registry.

    The device is registered under the entry's title, but that happens once,
    at setup. Renaming the entry writes the title alone, so without this the
    device page -- and every entity name Home Assistant resolves from it --
    keeps the old name until the next reload.

    ``name_by_user`` and not ``name``: that is the field the device page
    writes, and the one :func:`_async_setup_name_sync` reads back, so the two
    halves of a rename meet in the same place whichever end started it.
    """
    if not title:
        return
    registry = dr.async_get(hass)
    device = registry.async_get(device_id)
    if device is None or device.name_by_user == title:
        return
    registry.async_update_device(device_id, name_by_user=title)


@callback
def _follow_device_name(
    hass: HomeAssistant, device: dr.DeviceEntry | dr.ChildDeviceEntry, entry: ConfigEntry,
) -> None:
    """Carry a device rename back to the entry's title.

    ``name_by_user`` is what the device page writes and ``name`` what the
    integration registered, so that order is the name Home Assistant itself
    shows. Nothing is written when the title already says it, which is what
    keeps this and :func:`_follow_entry_title` from chasing each other.
    """
    name = (device.name_by_user or device.name or "").strip()
    if not name or entry.title == name:
        return
    hass.config_entries.async_update_entry(entry, title=name)


@callback
def _async_setup_name_sync(hass: HomeAssistant) -> None:
    """Keep ``entry.title`` saying what the device page says.

    A lizaIP can be renamed in two places that do not know about each other:
    the device page writes ``name_by_user``, the integrations card writes
    ``entry.title``. Reading both everywhere would mean threading a ``hass``
    through every log line and every label. Writing one from the other instead
    leaves a single name, so ``entry.title`` stays the answer it always was.
    """
    @callback
    def _renamed(event: Event[dr.EventDeviceRegistryUpdatedData]) -> None:
        device = renamed_device(hass, event)
        if device is None:
            return
        # `config_entry_id`, not the `config_entries` set: a device belongs to
        # exactly one entry since HA 2026.8 and the set stops working in 2027.10.
        entry = hass.config_entries.async_get_entry(device.config_entry_id)
        if entry is not None and entry.domain == DOMAIN and not is_ir_entry(entry):
            _follow_device_name(hass, device, entry)

    hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, _renamed)


def _watch_queue_targets(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Keep a queue sensor for every speaker the buttons point at.

    After the platforms, not before: the sensor platform is what can add
    them, and nothing can be added until it is set up.
    """
    from .config.const import CONFIG_CHANGED_EVENT
    from .config.media_queue import async_sync_sensors

    async def _sync(_event: Event[Any] | None = None) -> None:
        await async_sync_sensors(hass)

    entry.async_on_unload(hass.bus.async_listen(CONFIG_CHANGED_EVENT, _sync))
    entry.async_create_background_task(hass, _sync(), "lizaip queue sensors")


def _watch_server_language(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the entry when the server language changes.

    Entity names are resolved on the server, and ``EntityPlatform.async_setup``
    copies the wordings in once, when the platform is set up. Changing the
    language refills Home Assistant's own translation cache, but nothing
    re-reads it into a platform that is already running, so the buttons keep
    the language they were set up in until something reloads them. The
    frontend's own text switches over immediately, which makes the stale names
    look like a fault in the remote rather than a cache.

    Reloading is the supported way to pick the new wordings up: the entry is
    torn down and set up again, and the platform reads the translations
    afresh. The device reconnects as part of that, which is why this reacts to
    the language and nothing else -- the same event carries unrelated core
    settings such as the location, the currency and the unit system, and a
    remote that drops its connection whenever the elevation is corrected would
    be a poor trade.
    """
    setup_language = hass.config.language

    @callback
    def _language_changed(_event: Event) -> None:
        nonlocal setup_language
        if hass.config.language == setup_language:
            return
        device_logger(_LOGGER, entry).debug(
            "Server language changed from %s to %s; reloading so entity "
            "names follow", setup_language, hass.config.language,
        )
        # Updated before the reload is scheduled, so a second event for the
        # same change cannot queue a second reload.
        setup_language = hass.config.language
        hass.config_entries.async_schedule_reload(entry.entry_id)

    # Tied to the entry: a reload sets this up again, and without this the
    # listeners would stack up, one per reload, each scheduling its own.
    entry.async_on_unload(
        hass.bus.async_listen(EVENT_CORE_CONFIG_UPDATE, _language_changed)
    )


async def async_unload_entry(hass: HomeAssistant, entry: LizaIPConfigEntry) -> bool:
    """Unload a lizaIP config entry."""
    if is_ir_entry(entry):
        return await hass.config_entries.async_unload_platforms(entry, [Platform.REMOTE, Platform.BUTTON])
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        from .config.media_queue import async_sync_sensors
        from .config.media_queue.sensor import async_release
        from .config.page_resend import cancel_page_resend

        cancel_page_resend(entry.entry_id)

        # The queue sensors this entry added went with its platform; another
        # loaded entry adds them back.
        async_release(hass, entry.entry_id)
        await async_sync_sensors(hass)
        await async_unload_config_entry(hass, entry)
        # Before `disconnect()`: the cache lives on `runtime_data`, and Scripts
        # register themselves in `hass.data` with a strong reference, so nothing
        # reclaims them once the entry stops being reachable.
        await action_controller.async_unload_scripts(hass, entry.entry_id)
        await entry.runtime_data.connection.disconnect()
    return ok


async def async_remove_entry(hass: HomeAssistant, entry: LizaIPConfigEntry) -> None:
    """Clean up the WebSocket connection, storage, and caches for a permanently
    removed device.

    HA unloads a config entry before removing it, so `entry.runtime_data`'s
    WebSocket has normally already been closed by `async_unload_entry` and its
    listeners torn down by `async_unload_config_entry`. This runs the same
    teardown again defensively: if unload failed (or was skipped), a stale
    connection would otherwise remain reachable via `_find_connection()` in
    `device/websocket.py` even though the device it belongs to is gone.
    """
    if is_ir_entry(entry):
        return
    connection = entry_connection(entry)
    if connection is not None:
        # Defensive: normally already done by `async_unload_entry`, but a failed
        # or skipped unload would otherwise strand the compiled Scripts.
        await action_controller.async_unload_scripts(hass, entry.entry_id)
        await connection.disconnect()

    issues.async_clear(
        hass, entry,
        issues.ADDRESS_LOCKED, issues.ADDRESS_STALE, issues.PROTOCOL_MISMATCH,
    )

    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_device_by_identifier(
        (DOMAIN, entry.entry_id), entry.entry_id
    )
    device_id = device.id if device else None

    store: LizaRemoteStore | None = find_store(hass)
    if store and device_id:
        await store.async_remove_device(device_id)

    # Gestures and cycle positions are otherwise never evicted for a device
    # that no longer exists. Compiled scripts went with the connection above.
    action_controller.forget_remote(entry.entry_id)

    # Somebody may have just lost their only remote, and with it their reason
    # to see the panel at all.
    from .config.access import (
        async_notify_assignments_changed,
        async_reconcile_sidebar,
    )
    await async_reconcile_sidebar(hass)
    async_notify_assignments_changed(hass)
