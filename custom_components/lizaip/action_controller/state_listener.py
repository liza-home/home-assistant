"""Watching entity states and pushing icon updates to the device."""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event

from .. import optimistic
from ..config.text_style import settings_theme, toggle_enabled
from ..const import SIGNAL_ICON_UPDATE, SIGNAL_PREDICTED_UPDATE
from ..config.const import is_hidden, step_service
from ..shared.logs import device_logger
from ..shared.i18n import get_ui_language, language_scope
from ..shared.tokens import button_scope, page_scope
from ..shared.icon_urls import resolve_icon_url
from ..state_icon import (
    icon_style_for_entities,
    is_styleable,
    read_icon_style_options,
)
from ..shared.variables_calc import read_variables_interval
from ..shared.variables_calc import variables_scope
from ._state import _DEFAULT_PAGE_ID
from ..runtime import get_assignments, get_store, resolve_device_id
from .helpers import _noop, resolve_target_entities
from .icons import _compute_next_state_tooltip, _match_state_icon, toggle_icon
from .toggle import representative_steps, runtime_assign

_LOGGER = logging.getLogger(__name__)

# One button, with everything about it that a flush would otherwise have to
# recompute per state event: which page it sits on, the assignment as it will
# actually run, and the entities that can move it.
_IndexedButton = tuple[int, str, Any, str, dict[str, Any], str, list[str]]


async def _index_buttons_by_entity(
    hass: HomeAssistant,
    device_id: str,
    pages: list[Any],
    toggles: bool,
) -> dict[str, list[_IndexedButton]]:
    """Map each watched entity to the buttons a change to it can repaint.

    Built once per flush and thrown away after, which is what makes it safe:
    every input (the page list, the assignments, the toggle setting, the
    target resolution) is read under the flush lock and cannot change while
    the flush runs. Without it the flush walked entities x actions x pages and
    asked the store for a page's assignments inside that walk, so a remote
    with a full page set paid thousands of store reads and target
    resolutions for a single light turning on.

    A button with no step is dropped here rather than skipped in the loop: its
    service is what selects the glyph, so there is nothing to paint without it.
    """
    index: dict[str, list[_IndexedButton]] = {}
    for page in pages:
        if not isinstance(page, dict) or is_hidden(page):
            continue
        pid = page.get("id", _DEFAULT_PAGE_ID)
        page_color = page.get("default_color", "")
        template = page.get("template")
        # `${_device}` in a target resolves against the page it sits on, so the
        # scope has to be open while the targets are worked out, exactly as it
        # was when this happened inside the flush loop.
        with page_scope(template):
            for btn_key, assign in await get_assignments(hass, device_id, pid):
                assign = runtime_assign(assign, toggles)
                config = assign.get("config", [])
                step = config[0] if isinstance(config, list) and config else {}
                service = step_service(config) or ""
                if not service:
                    continue
                targets = resolve_target_entities(step, hass)
                entry: _IndexedButton = (
                    pid, page_color, template, btn_key, assign, service, targets,
                )
                # A cycle rule may point at a different entity from the
                # assignment it sits on, and its label reads that one.
                movers = set(targets)
                for rep in representative_steps(assign):
                    if rep is not step:
                        movers.update(resolve_target_entities(rep, hass))
                for eid in movers:
                    index.setdefault(eid, []).append(entry)
    return index


class _StateListener:
    """Watches a remote's entities and pushes throttled icon/tooltip updates."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        device_id: str,
        store: Any,
        watched_entities: set[str],
    ) -> None:
        self._hass = hass
        self._entry = entry
        self._device_id = device_id
        self._store = store
        self._watched_entities = watched_entities
        self._dirty: set[str] = set()
        self._timer_handle: asyncio.TimerHandle | None = None
        # Keyed by (page_id, button_key), as read off the pushed updates.
        self._last_sent: dict[tuple[int | None, str | None], tuple[str | None, str | None]] = {}
        # -inf, not 0: `time.monotonic()` has an arbitrary origin, so "never
        # flushed" has to be a value no elapsed-time comparison can mistake for
        # "just did". Monotonic rather than `hass.loop.time()` because this only
        # ever measures an interval, and a plain clock is one less thing for a test
        # double to have to imitate.
        self._last_flush = float("-inf")
        # One flush at a time. Without it a second flush can start while the first
        # is still reading pages and resolving icons, letting a stale update
        # overtake a newer one on the wire.
        self._flush_lock = asyncio.Lock()
        # The in-flight flush task, so unload can cancel it instead of letting it
        # keep touching `store` and `entry` after the listener is gone.
        # Flushes serialise on `flush_lock`, so a second can be created and queued
        # while the first is still running. Holding only the newest would leave the
        # older one to go on touching `store` and `entry` after unload cancelled
        # the handle it was not in.
        self._flush_tasks: set[asyncio.Task[Any]] = set()
        self._button_index: dict[str, list[_IndexedButton]] | None = None
        self._button_index_key: tuple[int, bool] | None = None
        self._unsubs = [
            async_track_state_change_event(hass, watched_entities, self._on_state_change),
            async_dispatcher_connect(hass, SIGNAL_PREDICTED_UPDATE, self._on_predicted),
            async_dispatcher_connect(
                hass, SIGNAL_ICON_UPDATE.format(device_id), self._on_pushed,
            ),
        ]

    @callback
    def _flush(self) -> None:
        self._timer_handle = None
        self._last_flush = time.monotonic()
        entities = list(self._dirty)
        self._dirty.clear()
        task = self._hass.async_create_task(self._async_flush(entities))
        self._flush_tasks.add(task)
        task.add_done_callback(self._flush_tasks.discard)

    async def _async_flush(self, entities: list[str]) -> None:
        async with self._flush_lock:
            await self._async_flush_locked(entities)

    async def _get_button_index(
        self,
        current_pages: list[dict[str, Any]],
        toggles: bool,
    ) -> dict[str, list[tuple[Any, str, Any, str, dict[str, Any], str, list[str]]]]:
        """Return the entity-to-buttons index, reusing it while store revision matches."""
        # Built once per store revision, keyed by the entity that can move it,
        # so a burst of state events reuses the index instead of walking every
        # page x button on each flush.
        rev_fn = getattr(self._store, "revision", None)
        rev = rev_fn(self._device_id) if callable(rev_fn) else None
        index_key = (rev, toggles) if isinstance(rev, int) else None
        if index_key is not None and self._button_index is not None and self._button_index_key == index_key:
            return self._button_index
        buttons_by_entity = await _index_buttons_by_entity(
            self._hass, self._device_id, current_pages, toggles,
        )
        if index_key is not None:
            self._button_index = buttons_by_entity
            self._button_index_key = index_key
        return buttons_by_entity

    async def _compute_button_update(
        self,
        *,
        eid: str,
        state: Any,
        pid: Any,
        page_color: str,
        template: Any,
        btn_key: str,
        assign: dict[str, Any],
        service: str,
        targets: list[str],
        action_icon: str | None,
        theme_icons: Any,
        theme_id: str,
        style_options: Any,
        names: dict[Any, str],
        get_service_icons: Any,
        resolve_button_icon: Any,
        live_button_icon_fn: Any,
    ) -> dict[str, Any] | None:
        """Compute one button's icon/tooltip update payload, or None if unchanged."""
        hass = self._hass
        entry = self._entry
        # No early-out on a missing `action_icon` here. A one-way
        # service (light.turn_on / turn_off) has a fixed glyph, so
        # `_match_state_icon` returns None, and so does a toggle's
        # derived action -- yet both can still need a repaint, one for
        # its tint and one for its next rule. Neither is knowable until
        # the button is in hand, so the decision is taken below.
        # `${_device}` in a tile or tooltip is this page's device, or
        # on a plain page the button's own entity.
        with page_scope(template), button_scope(
            targets[0] if targets else None, hass,
        ), language_scope(get_ui_language(hass, entry)), variables_scope(entry):
            # A toggle rule outranks every other source: it is
            # the only one that knows the button is about to do
            # something other than its declared action, so letting
            # state_icons win would paint a lie. Rule icons are
            # optional, so None falls through to the usual ladder.
            rule_glyph = toggle_icon(
                assign, state, entry.entry_id, pid, btn_key,
                eid.split(".")[0], hass=hass, icons=theme_icons,
            )
            tooltip: str | None
            # A label with a placeholder reads the entity, so
            # it must be recomputed whenever that entity moves,
            # even when the glyph never changes.
            dynamic_tooltip = "${" in str(assign.get("tooltip") or "")
            if rule_glyph or action_icon:
                # The sync's order: a rule glyph (already resolved
                # by `toggle_icon`), then what `live_button_icon`
                # gives.
                icon = rule_glyph or live_button_icon_fn(
                    assign, state, service, action_icon, hass, theme_icons,
                )
                if not icon:
                    return None
                tooltip = _compute_next_state_tooltip(
                    assign, state, hass, entry,
                    names.get(assign.get("action_id")),
                )
            elif is_styleable(eid) or dynamic_tooltip:
                # Colour-only: resolve the glyph through the *same*
                # function the sync used, so a recolour cannot
                # become a redraw.
                icon = resolve_button_icon(
                    assign, hass, await get_service_icons(), icons=theme_icons,
                )
                if not icon:
                    return None
                # Absent for a pure recolour, so the device
                # keeps the label the sync gave it. Present
                # when the label itself reads the entity.
                tooltip = _compute_next_state_tooltip(
                    assign, state, hass, entry,
                    names.get(assign.get("action_id")),
                ) if dynamic_tooltip else None
            else:
                # Nothing to say: no rule, no state glyph, no
                # tint this entity could carry, and a label that
                # reads nothing from it.
                return None
            # Only the tile is styled; the tooltip keeps the page
            # colour, as a tinted label is only harder to read.
            # Resolved from the whole target, not from `state`: an
            # area- or device-targeted button has several entities,
            # and taking the style of whichever one happened to
            # change lets an off lamp wipe a lit one's, with the
            # winner decided by set-iteration order.
            tile_style = icon_style_for_entities(
                hass, targets, page_color, step=style_options.step,
                fill=style_options.fill, tint=style_options.tint,
                service=service,
            )
            resolved = resolve_icon_url(
                icon,
                color=tile_style.color,
                percent=tile_style.percent,
                theme=theme_id,
                radius=style_options.radius,
            )
            return {
                "page_id": pid,
                "button_key": btn_key,
                "icon": resolved,
                "tooltip": tooltip,
                "page_color": page_color,
            }

    async def _async_flush_locked(self, entities: list[str]) -> None:
        # Inline: button_rendering -> action_controller -> this module, so a
        # top-level import re-enters a half-built package (and `lizaip.reload`
        # re-executes both in its own order). Reusing the full sync's resolver
        # is what keeps the live push and the sync agreeing on the glyph.
        from ..config.button_rendering import (
            _get_service_icons,
            _resolve_button_icon,
            library_names,
            live_button_icon,
        )

        hass = self._hass
        entry = self._entry
        device_id = self._device_id
        store = self._store

        current_pages = await store.async_get_pages(device_id)
        # Lazy, at most once per flush: only the one-way branch needs it, and it
        # is the expensive part of this function.
        service_icons: dict[str, Any] | None = None

        async def _lazy_service_icons() -> dict[str, Any]:
            nonlocal service_icons
            if service_icons is None:
                service_icons = await _get_service_icons(hass)
            return service_icons

        updates: list[dict[str, Any]] = []
        # Resolved once per flush, not per button: it cannot change mid-flush,
        # and `device_sync` hoists the identical call for the same reason.
        style_options = read_icon_style_options(getattr(entry, "options", None))
        # Read once per flush for the same reason as the options above: the
        # remote's settings cannot change mid-flush, and the per-button filter
        # below must not ask the store once per button.
        flush_settings = await store.async_get_settings(device_id)
        toggles = toggle_enabled(flush_settings)
        # The remote's theme, read with the settings it lives in: it decides
        # the icon table below and rides in every URL this flush builds, so a
        # live repaint and a full sync cannot draw different pictures.
        flush_theme = settings_theme(flush_settings)
        # As the sync reads it: a label that is only its library entry's name
        # gives way to the derived one, any other label is printed as it reads.
        # Any key: a button's `action_id` is whatever its assignment holds.
        names: dict[Any, str] = library_names(await store.async_get_action_library(device_id))
        theme_icons = flush_theme.icons
        buttons_by_entity = await self._get_button_index(current_pages, toggles)
        for eid in entities:
            state = hass.states.get(eid)
            if not state:
                continue
            # Memoised across the buttons this entity moves: one service
            # commonly backs several of them, and the match only depends on
            # the service and the state.
            state_icon_cache: dict[str, str | None] = {}
            for pid, page_color, template, btn_key, assign, service, targets in (
                buttons_by_entity.get(eid, ())
            ):
                if service in state_icon_cache:
                    action_icon = state_icon_cache[service]
                else:
                    action_icon = _match_state_icon(service, state, theme_icons)
                    state_icon_cache[service] = action_icon
                upd = await self._compute_button_update(
                    eid=eid,
                    state=state,
                    pid=pid,
                    page_color=page_color,
                    template=template,
                    btn_key=btn_key,
                    assign=assign,
                    service=service,
                    targets=targets,
                    action_icon=action_icon,
                    theme_icons=theme_icons,
                    theme_id=flush_theme.theme_id,
                    style_options=style_options,
                    names=names,
                    get_service_icons=_lazy_service_icons,
                    resolve_button_icon=_resolve_button_icon,
                    live_button_icon_fn=live_button_icon,
                )
                if upd is not None:
                    updates.append(upd)

        if not updates:
            return

        changed = self._dedupe_updates(updates)
        if changed:
            async_dispatcher_send(hass, SIGNAL_ICON_UPDATE.format(device_id), changed)

    def _dedupe_updates(self, updates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Drop unchanged updates and elide unchanged tooltips from changed ones."""
        by_key = {(u["page_id"], u["button_key"]): u for u in updates}
        changed: list[dict[str, Any]] = []
        for key, upd in by_key.items():
            previous = self._last_sent.get(key)
            current = (upd["icon"], upd.get("tooltip"))
            if previous == current:
                continue
            self._last_sent[key] = current
            # The device fetches every field it is handed, so repeating a
            # tooltip that did not change buys a second image request per
            # button and per page. A brightness ramp only ever moves the tile,
            # and one lamp can occupy a button on several pages, so that is the
            # difference between one fetch and six for a single dimmer step --
            # on a device that already takes up to a second to acknowledge a
            # set_page. Omitting the key is how the consumer is told to keep
            # the tooltip it has; `last_sent` still records the real value, so
            # a later genuine change is still detected.
            if previous is not None and previous[1] == current[1]:
                upd = {**upd, "tooltip": None}
            changed.append(upd)
        return changed

    @callback
    def _mark_dirty(self, eid: str) -> None:
        self._dirty.add(eid)

        if self._timer_handle is not None:
            self._timer_handle.cancel()
            self._timer_handle = None

        # The remote's own "update interval" setting is the shortest gap
        # between two pushes; never push more often than that.
        window = read_variables_interval(getattr(self._entry, "options", None)) / 1000
        elapsed = time.monotonic() - self._last_flush
        # Leading edge: a change after a quiet spell goes out at once, as
        # there is no burst to pace yet. `last_sent` drops no-op flushes.
        if elapsed >= window:
            self._flush()
            return

        # Mid-burst: wait out what is left of the window. Not restarted by
        # later events, so a held dimmer keeps updating once per window.
        delay = max(0.0, window - elapsed)
        self._timer_handle = self._hass.loop.call_later(delay, self._flush)

    @callback
    def _on_state_change(self, event: Event[EventStateChangedData]) -> None:
        eid = event.data["entity_id"]
        # A real update is the authority, so let it retire any prediction it
        # agrees with before the flush reads the entity back. `settle` keeps a
        # prediction the lamp has not reached yet, which is what stops a
        # mid-ramp report from yanking the tile back down.
        optimistic.settle(self._hass.states.get(eid))
        self._mark_dirty(eid)

    @callback
    def _on_predicted(self, eid: str) -> None:
        # Through the same throttle as a real change, so a drag cannot outrun
        # the device.
        if eid in self._watched_entities:
            self._mark_dirty(eid)

    @callback
    def _on_pushed(self, updates: list[dict[str, Any]]) -> None:
        # A press paints its tile straight away (an optimistic guess, a cycle
        # step) without passing through here. Unless `last_sent` hears of it,
        # the confirming state reads as "unchanged since my last push" and is
        # dropped: a wrong guess is never corrected, and a label the press
        # replaced is never put back. Our own pushes echo back here harmlessly.
        for upd in updates:
            key = (upd.get("page_id"), upd.get("button_key"))
            tooltip = upd.get("tooltip")
            if tooltip is None:
                tooltip = (self._last_sent.get(key) or (None, None))[1]
            self._last_sent[key] = (upd.get("icon"), tooltip)

    def cleanup(self) -> None:
        """Unsubscribe all listeners and cancel any pending or in-flight flush."""
        for unsub in self._unsubs:
            unsub()
        if self._timer_handle is not None:
            self._timer_handle.cancel()
            self._timer_handle = None
        # A flush started moments before unload would otherwise go on reading
        # the store and pushing to a device this entry no longer owns. Every
        # in-flight flush is cancelled, not just the most recent.
        for task in list(self._flush_tasks):
            if not task.done():
                task.cancel()
        self._flush_tasks.clear()
        self._dirty.clear()
        # Predictions deliberately survive this. They are module-level and keyed
        # by entity alone, while this runs once per config entry: two remotes
        # watching one lamp would have the first unload drop the second's live
        # prediction and cancel its expiry, leaving its tile on a guess nothing
        # would correct. Settlement and the TTL own that lifecycle instead, and
        # the TTL is short enough that a reload cannot inherit a stale guess.


# ---------------------------------------------------------------------------
# State listener — tracks entity changes → sends icon updates
# ---------------------------------------------------------------------------

async def setup_state_listener(
    hass: HomeAssistant, entry: ConfigEntry,
) -> Callable[[], None]:
    """Watch entities used in button assignments; send icon updates when they change.

    Returns a cleanup callable.
    """
    log = device_logger(_LOGGER, entry)
    device_id = resolve_device_id(hass, entry.entry_id)
    if not device_id:
        return _noop

    store = get_store(hass)
    pages = await store.async_get_pages(device_id)

    # The index's own keys, with every rule included (toggles on): the watch
    # set and what a flush can repaint cannot drift apart.
    watched_entities = set(
        await _index_buttons_by_entity(hass, device_id, pages, True),
    )

    if not watched_entities:
        log.debug("State listener: nothing to watch")
        return _noop

    log.debug("State listener: watching %d entities", len(watched_entities))
    return _StateListener(hass, entry, device_id, store, watched_entities).cleanup
