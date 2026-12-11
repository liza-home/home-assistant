"""Service handlers for the lizaIP integration."""
from __future__ import annotations

import asyncio
from functools import partial
import base64
import binascii
import logging
from collections.abc import Collection
from typing import TYPE_CHECKING, Any

# HA types its schemas as probatio; the tests stub voluptuous, which stays the runtime import.
if TYPE_CHECKING:
    import probatio as vol
else:
    import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.target import (
    TargetSelection,
    async_extract_referenced_entity_ids,
)

from ..const import DOMAIN
from ..ir.sender import async_send_key, pressing_entry_id
from .voice import pressing_button
from ..config.internal_commands import (
    InternalCommand,
    InternalCommandError,
    build_page_context,
    enabled_commands,
)
from ..runtime import (
    entry_connection,
    entry_device_id,
    find_store,
    is_ir_entry,
)
from ..shared.authorship import as_system
from ..shared.logs import device_logger
from ..config.const import PAGE_HIDDEN_KEY, is_own_hidden
from ..config.events import fire_config_changed
from ..config.page_templates.refresh import async_refresh_page

_LOGGER = logging.getLogger(__name__)


def _single(value: Any) -> Any:
    """Unwrap a single-item or empty list from a target field."""
    return value[0] if isinstance(value, list) and value else (None if isinstance(value, list) else value)


async def _async_handle_firmware_update(hass: HomeAssistant, call: ServiceCall) -> None:
    """Push a firmware URL to one or all connected lizaIP devices."""
    url: str = call.data["url"]

    for entry in _target_entries(hass, call.data):
        device_logger(_LOGGER, entry).info(
            "lizaip.firmware_update: sending update request: %s", url,
        )
        await entry.runtime_data.connection.update_firmware(url)


async def _async_send_blob(hass: HomeAssistant, call: ServiceCall) -> None:
    """Have the targeted remotes, or every remote, transmit an IR code."""
    ir_blob = call.data["ir_blob"].strip()
    try:
        if not base64.b64decode(ir_blob, validate=True):
            raise ValueError("empty")
    except (binascii.Error, ValueError):
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="invalid_ir_blob",
        ) from None
    if (via := call.data.get("via")) is not None:
        remote = _remote_of_device(hass, via)
        if not ((conn := entry_connection(remote)) and conn.connected):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="not_connected",
            )
        entries = [remote]
    else:
        entries = _target_entries(hass, call.data)
    for entry in entries:
        device_logger(_LOGGER, entry).debug("lizaip.send_ir: %d bytes", len(ir_blob))
        await entry.runtime_data.connection.send_ir(ir_blob)


async def _async_send_key(hass: HomeAssistant, call: ServiceCall) -> None:
    """Have the chosen remote transmit a key of an IR device."""
    from ..ir.page_codes import ir_device_of

    device_id, key = _single(call.data.get("device_id")), call.data.get("key")
    if (button := _single(call.data.get("entity_id"))) is not None:
        reg = er.async_get(hass).async_get(button)
        if reg is None or reg.platform != DOMAIN or reg.domain != "button" or not reg.device_id:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="ir_not_an_ir_device",
                translation_placeholders={"device": button},
            )
        device_id, key = reg.device_id, reg.original_name
    if device_id is None or key is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="ir_not_an_ir_device",
            translation_placeholders={"device": str(device_id)},
        )
    device = ir_device_of(hass, device_id)
    if device is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="ir_not_an_ir_device",
            translation_placeholders={"device": device_id},
        )
    if (via := call.data.get("via")) is not None:
        remote = _remote_of_device(hass, via)
    else:
        chosen = hass.config_entries.async_get_entry(call.data.get("config_entry_id", ""))
        if chosen is None or chosen.domain != DOMAIN or is_ir_entry(chosen):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="not_a_remote",
            )
        remote = chosen
    await async_send_key(hass, device, key, remote, call.context)


async def _async_handle_send_ir(hass: HomeAssistant, call: ServiceCall) -> None:
    """Transmit an IR code: the ``ir_blob`` given, else a key of an IR device."""
    if call.data.get("ir_blob") is not None:
        await _async_send_blob(hass, call)
    else:
        await _async_send_key(hass, call)


async def _async_handle_launch_app(hass: HomeAssistant, call: ServiceCall) -> None:
    """Start an app on a TV.

    A Samsung TV from 2022 on drops the launch Home Assistant's integration
    sends, so it is started over the TV's REST API; any other player gets
    ``media_player.play_media`` with an ``app``.
    """
    from ..config.page_templates.tv_platform.samsung_tv import launch, samsung_host

    app_id = call.data["app_id"]
    for entity_id in call.data["entity_id"]:
        if host := samsung_host(hass, entity_id):
            if not await launch(hass, host, app_id):
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="app_not_started",
                    translation_placeholders={"entity_id": entity_id, "app_id": app_id},
                )
            continue
        await hass.services.async_call(
            "media_player", "play_media",
            {"entity_id": entity_id, "media_content_id": app_id, "media_content_type": "app"},
            blocking=True, context=call.context,
        )


def _voice_entries(hass: HomeAssistant, data: Any) -> list[ConfigEntry]:
    """The remotes a voice call names; a button step naming none means its own remote."""
    if _selected_entry_ids(hass, data) is None and (entry_id := pressing_entry_id.get()):
        data = {**data, "config_entry_id": entry_id}
    return _target_entries(hass, data)


async def _async_handle_start_voice(hass: HomeAssistant, call: ServiceCall) -> None:
    """Have the remote record and pass what it hears to Assist (PROTOCOL.md §14).

    Run from a button press, releasing that button ends the recording.
    """
    pressing = pressing_entry_id.get()
    results = await asyncio.gather(
        *(
            entry.runtime_data.connection.voice.async_start(
                hass, call.context,
                hold_button=pressing_button.get() if entry.entry_id == pressing else None,
            )
            for entry in _voice_entries(hass, call.data)
        ),
        return_exceptions=True,
    )
    # Every remote gets its start; the first failure is reported afterwards.
    for result in results:
        if isinstance(result, BaseException):
            raise result


async def _async_handle_stop_voice(hass: HomeAssistant, call: ServiceCall) -> None:
    """End the remote's recording; ``cancel`` also abandons the run."""
    for entry in _voice_entries(hass, call.data):
        entry.runtime_data.connection.voice.stop(cancel=call.data.get("cancel", False))


async def _async_handle_set_page_visibility(hass: HomeAssistant, call: ServiceCall) -> None:
    """Show or hide one page of the targeted remotes."""
    page_id: int = call.data["page_id"]
    visible: Any = call.data["visible"]
    store = find_store(hass)
    selected = _selected_entry_ids(hass, call.data)
    entries = [
        e for e in hass.config_entries.async_entries(DOMAIN)
        if selected is None or e.entry_id in selected
    ]
    if store is None or not entries:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_devices")

    for entry in entries:
        device_id = entry_device_id(entry)
        pages = await store.async_get_pages(device_id) if device_id else []
        page = next((p for p in pages if p["id"] == page_id), None)
        if device_id is None or page is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="page_not_found",
                translation_placeholders={"page_id": str(page_id)},
            )
        hide = not is_own_hidden(page) if visible == "toggle" else not visible
        if hide == is_own_hidden(page):
            continue
        with as_system():
            await store.async_update_page(device_id, page_id, {PAGE_HIDDEN_KEY: hide})
        fire_config_changed(hass, entry.entry_id)
        if not hide:
            await async_refresh_page(hass, device_id, page_id)


def async_register_services(hass: HomeAssistant) -> None:
    """Register all lizaIP device services.

    Each service guards itself rather than sharing one "did we register
    anything?" check, so calling this again still fills in whatever is missing.
    """
    services: tuple[tuple[str, Any, vol.Schema], ...] = (
        (
            "firmware_update",
            _async_handle_firmware_update,
            vol.Schema({
                vol.Required("url"): cv.url,
                vol.Optional("config_entry_id"): cv.string,
            }),
        ),
        (
            "send_ir",
            _async_handle_send_ir,
            vol.Schema({
                vol.Optional("ir_blob"): cv.string,
                vol.Optional("key"): cv.string,
                vol.Optional("via"): cv.string,
                vol.Optional("config_entry_id"): cv.string,
                # Raw target keys: the remotes of an ir_blob, or the IR key button
                # (entity_id) / IR device (device_id) of a key.
                **cv.TARGET_SERVICE_FIELDS,
            }),
        ),
        (
            "launch_app",
            _async_handle_launch_app,
            vol.Schema({
                vol.Required("entity_id"): cv.entity_ids,
                vol.Required("app_id"): cv.string,
            }),
        ),
        (
            "start_voice",
            _async_handle_start_voice,
            vol.Schema({
                vol.Optional("config_entry_id"): cv.string,
                **cv.TARGET_SERVICE_FIELDS,
            }),
        ),
        (
            "stop_voice",
            _async_handle_stop_voice,
            vol.Schema({
                vol.Optional("cancel", default=False): cv.boolean,
                vol.Optional("config_entry_id"): cv.string,
                **cv.TARGET_SERVICE_FIELDS,
            }),
        ),
        (
            "set_page_visibility",
            _async_handle_set_page_visibility,
            vol.Schema({
                vol.Optional("entity_id"): cv.entity_ids,
                vol.Optional("device_id"): cv.ensure_list,
                vol.Optional("area_id"): cv.ensure_list,
                vol.Optional("floor_id"): cv.ensure_list,
                vol.Optional("label_id"): cv.ensure_list,
                vol.Required("page_id"): vol.All(vol.Coerce(int), vol.Range(min=1)),
                vol.Required("visible"): vol.Any(cv.boolean, "toggle"),
            }),
        ),
    )

    for name, handler, schema in services:
        if not hass.services.has_service(DOMAIN, name):
            hass.services.async_register(
                DOMAIN, name, partial(handler, hass), schema=schema,
            )

    for command in enabled_commands():
        if not hass.services.has_service(DOMAIN, command.service):
            _register_internal_command(hass, command)

    _LOGGER.debug("Registered lizaIP services")


def _entry_ids_from_devices(hass: HomeAssistant, device_ids: Collection[str]) -> set[str]:
    """Config entry ids of the given devices; the caller narrows them to ours.

    Reads ``config_entry_id`` rather than the ``config_entries`` set, like the
    rename listener in ``__init__``: since HA 2026.8 a device belongs to exactly
    one entry, and the set stops working in 2027.10.
    """
    if not device_ids:
        return set()

    dev_reg = dr.async_get(hass)
    entry_ids: set[str] = set()
    for device_id in device_ids:
        device = dev_reg.async_get(device_id)
        if device is not None and device.config_entry_id:
            entry_ids.add(device.config_entry_id)
    return entry_ids


def _entry_ids_from_entities(hass: HomeAssistant, entity_ids: Collection[str]) -> set[str]:
    """Config entry ids of the given entities."""
    if not entity_ids:
        return set()

    registry = er.async_get(hass)
    entry_ids: set[str] = set()
    for entity_id in entity_ids:
        entity = registry.async_get(entity_id)
        if entity is not None and entity.config_entry_id:
            entry_ids.add(entity.config_entry_id)
    return entry_ids


def _selected_entry_ids(hass: HomeAssistant, data: Any) -> set[str] | None:
    """Config entry ids a call names, or ``None`` when it names none.

    ``None`` and ``set()`` are deliberately different answers. A call with no
    target at all addresses every connected device, which is the documented
    behaviour of these services; a call that *did* name a target which resolves
    to nothing must not quietly widen into that same "all devices". Navigating
    every remote in the house because an area no longer holds a lizaIP device
    is the one outcome worse than an error message.

    The target kinds are not walked here: HA's own helper expands floor to area
    to device and follows labels. ``config_entry_id`` is handled separately, as
    it is this integration's own addition to the target. Entry ids from other
    integrations can come back and are dropped by the caller.
    """
    payload = data if isinstance(data, dict) else {}

    entry_id = payload.get("config_entry_id")
    entry_ids = {entry_id} if entry_id else set()
    selection = TargetSelection(payload)

    if not selection.has_any_target and not entry_ids:
        return None

    selected = async_extract_referenced_entity_ids(hass, selection)

    entry_ids |= _entry_ids_from_devices(hass, selected.referenced_devices)
    entry_ids |= _entry_ids_from_entities(
        hass, selected.referenced | selected.indirectly_referenced
    )

    return entry_ids


def _remote_of_device(hass: HomeAssistant, device_id: str) -> ConfigEntry:
    """The remote whose registry device *device_id* is."""
    device = dr.async_get(hass).async_get(device_id)
    entry = hass.config_entries.async_get_entry(device.config_entry_id) if device else None
    if entry is None or entry.domain != DOMAIN or is_ir_entry(entry):
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_a_remote")
    return entry


def _target_entries(hass: HomeAssistant, data: Any) -> list[Any]:
    """Connected config entries a service call addresses.

    Takes the whole call data rather than one id because a target can be
    written five ways — device, area, floor, label, entity — on top of the
    ``config_entry_id`` field, and a handler that reads only the field it knows
    about would treat the other four as "no target given".

    Raises rather than returning an empty list: "nothing happened" is
    indistinguishable from success in a service call, so the user has to be
    told which of the two reasons applies.
    """
    entries = hass.config_entries.async_entries(DOMAIN)
    selected = _selected_entry_ids(hass, data)
    if selected is not None:
        entries = [e for e in entries if e.entry_id in selected]

    if not entries:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="no_devices",
        )

    connected = [
        e for e in entries
        if (conn := entry_connection(e)) is not None and conn.connected
    ]
    if not connected:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="not_connected",
        )
    return connected


async def _page_context(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    """The pages of *entry*'s device, as an internal command sees them.

    An empty context would read as "no page list at hand" and make every name
    unresolvable, so a device whose pages cannot be read reports that rather
    than silently rejecting names it has no opinion about.
    """
    store = find_store(hass)
    device_id = entry_device_id(entry)
    if store is None or not device_id:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="no_pages",
        )
    return build_page_context(await store.async_get_pages(device_id))


def _validated_params(
    command: InternalCommand, data: dict[str, Any], context: dict[str, Any],
) -> dict[str, Any]:
    """Build *command*'s params, reporting a bad payload the way HA expects.

    Kept as a function rather than a ``try`` around the call site because the
    call site moves: resolution used to happen once before the target loop and
    now happens per entry inside it, and on the way it briefly escaped the
    guard — the raw error then left the service handler and the REST API
    answered a mistyped page name with a 500 instead of a validation message.
    Going through here means a future call site cannot forget the conversion.
    """
    try:
        return command.build_params(data, context)
    except InternalCommandError as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key=err.translation_key,
            translation_placeholders=err.translation_placeholders,
        ) from err


def _register_internal_command(hass: HomeAssistant, command: InternalCommand) -> None:
    """Expose one device-local command as an ordinary HA service.

    Device-local commands are executed by the remote itself when they sit on a
    button, but they are registered here as real services so they also work
    from automations, scripts and the generic action editor — and so a button
    step can be written as a plain ``action: lizaip.<command>``.
    """

    async def _handle(call: ServiceCall) -> None:
        for entry in _target_entries(hass, call.data):
            # Per entry, not once: a target named "Living Room" is a different
            # page on every device, so the payload has to be resolved against
            # the pages of the device it is about to be sent to.
            context = await _page_context(hass, entry)
            params = _validated_params(command, dict(call.data), context)

            device_logger(_LOGGER, entry).debug(
                "%s: sending %s", command.full_service, params,
            )
            await command.run(entry.runtime_data.connection, params)

    hass.services.async_register(
        DOMAIN,
        command.service,
        _handle,
        schema=command.schema,
    )
