/**
 * lizaIP config panel: the `lizaip-panel` custom element.
 *
 * This file holds the element's lifecycle, state and shared interactions; each
 * tab and concern lives in its own `lizaip-*.js` mixin (the Buttons tab in
 * `buttons/`, page operations in `lizaip-pages.js`, the add-page dialog in
 * `lizaip-add-page.js`, the CSS in `styles/`), all assigned onto the prototype
 * at the bottom of this file. The Devel tab embeds the `lizaip_devel` panel.
 */

import { STYLES } from "./lizaip-styles.js";
import { applyMixins } from "./lizaip-mixins.js";
import { adoptStyles } from "./lizaip-stylesheet.js";
import { DataMixin } from "./lizaip-data.js";
import { HelpersMixin, syncCustomIcons } from "./lizaip-helpers.js";
import { EditorMixin } from "./lizaip-editor.js";
import { VariablesMixin } from "./lizaip-variables.js";
import { A11yMixin } from "./lizaip-a11y.js";
import { I18nMixin } from "./lizaip-i18n.js";
import { StatesMixin } from "./lizaip-states.js";
import {
  ButtonsViewMixin,
  OVERRIDABLE_FIXED_BUTTONS,
  isGridBtn,
  isConfigured,
} from "./lizaip-buttons-view.js";
import { SettingsViewMixin } from "./lizaip-settings-view.js";
import { RestoreViewMixin } from "./lizaip-restore-view.js";
import { ThemeDownloadMixin } from "./lizaip-theme-download.js";
import { GuideViewMixin, PANEL_MIN } from "./lizaip-guide-view.js";
import { DiscoveryMixin } from "./lizaip-discovery.js";
import { PeopleViewMixin } from "./lizaip-people-view.js";
import { RouteMixin, ROUTE_PREFIX, TAB } from "./lizaip-route.js";

const DEVEL_PANEL = "lizaip-devel";
import { SETUP_STEP_ICONS } from "./lizaip-setup-steps.js";
import { AddPageMixin } from "./lizaip-add-page.js";
import { SubentryFlowMixin } from "./lizaip-subentry-flow.js";
import { PagesMixin } from "./lizaip-pages.js";
import { MenuMixin } from "./lizaip-menu.js";
import { DiagnosticsMixin } from "./lizaip-diagnostics.js";


/** The `_subscribe*` fields `disconnectedCallback` unsubscribes. */
const UNSUB_FIELDS = [
  "_configChangedUnsub", "_helloUnsub", "_labelRegistryUnsub", "_devicesUnsub", "_availabilityUnsub",
];

// Re-exported: the tests reach the registry through the panel module.

class LizaRemotePanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    // Parsed once and carried by the root itself, so the renders below can
    // replace the markup without the stylesheet being read again. Falsy only
    // where constructable stylesheets are missing, and then each render
    // inlines the `<style>` tag it always did.
    this._stylesAdopted = adoptStyles(this.shadowRoot);
    this._hass = null;
    this._narrow = false;
    this._devices = [];
    this._blueprint = null;
    this._currentEntry = null;

    // Action Library — service templates (no target).
    this._actions = [];
    this._editingActionIdx = -1;

    // Button assignments — action_id + full config (with target)
    this._assignments = {}; // { button_key: { action_id: "...", config: [{action, target, data}] } }
    this._pages = [];
    this._currentPageIdx = 0;
    this._pageCache = {};
    this._selectedButtonIdx = -1;
    // Which press rows are expanded, keyed `buttonKey:index`. Lives on the
    // panel, not in the DOM, because `_refreshButtonEntitySections` rebuilds
    // whole subtrees while the user is working -- a row they opened would
    // otherwise shut itself the moment they typed in it.
    //
    // Collapsed is the default because the list grows with the cycle -- six
    // presses is six headings and twelve fields, which buries the action list
    // the presses actually come from. The exception is a press just added:
    // `_applyCycle` opens it, because adding a step and then having to hunt
    // for its row is the one moment the user certainly wants it open.
    //
    // Keyed by button so switching selection needs no reset: the rows of a
    // button the user left open are still open when they come back to it.
    this._openPresses = new Set();
    // The grid button providing context for the fixed buttons, or null for
    // "page defaults". The second half of a two-level selection:
    // `_selectedButtonIdx` says what is being edited, `_contextKey` says under
    // which grid button.
    //
    // The panel had one selection, so clicking `button_volume_up` after
    // `button_3` simply replaced it — the state "button_3 is the context *and*
    // I am editing volume-up" was unreachable, and that is exactly the state
    // this feature is about. Context surviving the click is the whole trick.
    //
    // `null` is today's behaviour exactly, which is how the feature stays
    // opt-in and how "no button selected -> the fixed buttons have their
    // default config" is spelled — by absence, again.
    this._contextKey = null;
    // Whether the page's title row -- its logo/label -- is on show in the Page
    // Settings card.
    //
    // Reaching that card and editing the page's title used to be the same
    // gesture: any click that left no button selected opened the card with the
    // title banner already spelled out. But the card is what a page *lands on*
    // -- switching pages, deselecting a button, deleting one -- while the title
    // is a single stored string, so the most common way to arrive was also the
    // one that put the least-wanted control first. Selecting a page now offers
    // the colour and nothing else; the title answers to the one control that is
    // the title, `slider_horizontal` on the face.
    //
    // Held beside `_selectedButtonIdx` rather than inside it because a title is
    // not a button: the rest of the panel reads -1 as "no button is being
    // edited", which stays true while the title row is open.
    this._pageTitleSelected = false;
    this._pagesEditMode = false;
    // The button whose configuration is waiting to be put somewhere else, or
    // null when no move is in progress.
    //
    // A move is two gestures with a state in between, and that state has to be
    // visible or the second gesture is a guess. Held as a *key* rather than an
    // index because the blueprint is re-read on every render and an index is
    // only meaningful against the one it came from.
    this._moveSourceKey = null;

    this._activeTab = TAB.PAGES;
    // The running diagnostics build and its window. One at a time: the build
    // spends its time on the remote, and a second would only queue behind it.
    this._diagJob = null;
    this._diagDialog = null;
    // A configuration download in flight. No window -- it copies local files
    // and is over at once -- so this is only here to swallow a double click.
    this._configBusy = false;
    // A restore being written. Only the applying half: the reading half
    // happens inside the restore window, which says so itself, and the ⋮ has
    // nothing to add while a window is open in front of it.
    this._restoreBusy = null;
    // The open restore window, so a second ⋮ click does not stack another.
    this._restoreDialog = null;
    this._globalUsageDetails = {};
    // Pessimistic until a scan says otherwise: everything that deletes in bulk
    // reads this, and the unsafe answer is the optimistic one.
    this._usageScanComplete = false;
    this._initialized = false;
    this._loading = false;
    // Set once the first load has finished. `_initialized` is no substitute:
    // it is raised *before* `_init` runs, so it cannot tell "loading" from
    // "loaded" — and an availability edge arriving mid-init would be applied to
    // a device list that has not been fetched yet.
    this._initDone = false;
    // An availability edge that arrived while the panel was busy, to be applied
    // once it is not. Without it the edge is simply dropped, and since the
    // backend fires only on real transitions there is no second chance.
    this._availabilityStale = false;
    // The same deferral for the caller's scope: an assignment that moves
    // mid-load must still close a remote that is no longer theirs.
    this._scopeStale = false;
    // True while a page add/delete/reorder is in flight, so the config_changed
    // the backend fires mid-operation is ignored rather than raced against.
    this._pageOpInFlight = false;
    // A dynamic refresh announced during that operation, applied once it ends.
    this._refreshAfterPageOp = false;
    this._haComponentsLoaded = false;
    // Whether the build-static tables have been fetched already. `_init` runs
    // again on every re-attach, and these answer to the build rather than to
    // any remote, so a second fetch can only return what is already here.
    this._staticLoaded = false;
    this._sliderControlsLoaded = false;
    // The path last written to the address bar, so an unchanged selection
    // costs one string compare per render, and so the `location-changed` echo
    // of our own `replaceState` is recognised rather than followed.
    this._lastRoutePath = null;
    // True while `_routeNavigate` is fetching, so a second navigation cannot
    // interleave its load with the first one's.
    this._routeNavigating = false;
    this._serviceIconsCache = null;
    this._iconDefaults = null;
    this._sliderControls = [];
    this._internalCommands = [];
    this._labels = {};

    // Sequence state
    this._sequence = [];
    this._editorEl = null;

    // HA pickers whose popup is open; `_render` waits for them. See `_pickerOpen`.
    this._openPickers = new Set();
    this._pendingRender = false;
    this.addEventListener("picker-opened", (e) => this._openPickers.add(e.composedPath()[0]));
    this.addEventListener("picker-closed", (e) => this._onPickerClosed(e));

    // config_changed bookkeeping — see `_onConfigChanged`.
    this._selfSaveEchoUntil = 0;
    this._pendingConfigReload = false;
  }

  /**
   * Keep `.panel-narrow` and `--liza-toolbar-h` in step with the toolbar.
   *
   * This used to be `@media (max-width: 600px)`, which was right until the
   * guide drawer took a column out of the panel: a media query asks the
   * viewport, so a 500px panel inside a 1600px window was still told it was
   * roomy and kept a wide toolbar that then wrapped into a ragged stack.
   *
   * The bar is measured rather than the host because the two are no longer
   * the same width: the guide now starts *below* the toolbar, so the toolbar
   * keeps the whole panel while the view under it gives up the column. What
   * has to fit is the bar, so the bar is what is asked.
   *
   * Its height is published in the same pass, because that is where the
   * drawer's top edge goes and the bar is not a fixed 56px -- at 200% text it
   * wraps to two rows and three on a narrow panel.
   *
   * A ResizeObserver rather than a resize listener: the panel's width changes
   * without the window's when HA collapses its own sidebar. `container-type:
   * inline-size` would say the first half in CSS alone, but it makes the host
   * a containing block for `position: fixed` descendants, which is exactly
   * what the drawer relies on not being true.
   */
  _narrowWatch() {
    if (typeof ResizeObserver === "undefined") {
      // No observer here means no reflow, which is a WCAG 1.4.10 failure, so
      // fall back to the viewport: wrong under a collapsed HA sidebar, right
      // otherwise.
      this._narrowApply(window.innerWidth || 0);
      return;
    }
    this._narrowObs ||= new ResizeObserver((entries) => {
      const entry = entries[0];
      const box = entry?.borderBoxSize?.[0];
      // The border box, not the content box: the bar's own padding is part of
      // what it has to fit its contents into, and `contentRect` is the
      // documented fallback for an observer that reports neither.
      this._narrowApply(box ? box.inlineSize : entry?.contentRect?.width ?? 0);
      this._toolbarHeight(entry?.target);
    });
    // Every render replaces the bar, so the old node is observed and the new
    // one is not. Re-pointed here, which each render calls.
    const bar = this.shadowRoot?.querySelector(".toolbar");
    if (!bar || bar === this._narrowEl) return;
    this._narrowObs.disconnect();
    this._narrowObs.observe(bar);
    this._narrowEl = bar;
    // The observer's first callback is a frame away, and the drawer may be
    // restored before it arrives.
    this._toolbarHeight(bar);
    this._narrowApply(bar.getBoundingClientRect?.().width ?? 0);
  }

  _narrowApply(width) {
    // 0 is what a detached or display:none host reports; it is not narrow,
    // it is unmeasured, and acting on it flickers the toolbar on every hide.
    if (!width) return;
    this.classList.toggle("panel-narrow", width < PANEL_MIN);
  }

  /** Where the guide's top edge goes, so it starts under the bar. */
  _toolbarHeight(bar) {
    const height = bar?.getBoundingClientRect?.().height || 0;
    if (!height) return;
    this.style.setProperty("--liza-toolbar-h", `${Math.round(height)}px`);
  }

  _narrowStop() {
    this._narrowObs?.disconnect();
    this._narrowObs = null;
    this._narrowEl = null;
  }

  connectedCallback() {
    console.log("[lizaIP] connectedCallback, initialized:", this._initialized, "hass:", !!this._hass);
    this._a11yInit();
    this._narrowWatch();
    // On window, not the shadow root: after a click on a page thumb focus sits
    // on <body>, outside the panel, and the shadow root never hears the key.
    if (!this._pageDeleteKey) {
      this._pageDeleteKey = (e) => this._onPageDeleteKey(e);
      window.addEventListener?.("keydown", this._pageDeleteKey);
    }
    // Re-init when HA re-attaches the panel after navigation
    if (this._initialized && this._hass) {
      this._initialized = false;
      this._init();
    }
  }

  disconnectedCallback() {
    this._a11yStop();
    this._narrowStop();
    this._stopSettingsDemos?.();
    if (this._pageDeleteKey) {
      window.removeEventListener?.("keydown", this._pageDeleteKey);
      this._pageDeleteKey = null;
    }
    // Registered once by `_wireGotoLinks` and so not dropped by the render that
    // replaces the strip it draws over — this is the only place it can go.
    if (this._gotoLinkResize) {
      window.removeEventListener?.("resize", this._gotoLinkResize);
      this._gotoLinkResize = null;
    }
    // The handler coalesces into a frame callback, so a resize in the same
    // frame as the teardown would otherwise draw into a detached element.
    if (this._gotoLinkResizeFrame != null) {
      (typeof cancelAnimationFrame === "function" ? cancelAnimationFrame : clearTimeout)(
        this._gotoLinkResizeFrame,
      );
      this._gotoLinkResizeFrame = null;
    }
    // Same shape: the guide drawer watches the viewport for the width at which
    // it has to give up and become a dialog again.
    this._guideTeardown?.();
    // A subscription outlives the element otherwise, and its callback would
    // keep re-rendering a panel that is no longer in the document. Each field
    // holds the unsubscribe, or the promise of one while it is being set up.
    for (const field of UNSUB_FIELDS) {
      if (!this[field]) continue;
      Promise.resolve(this[field]).then(u => u && u()).catch(() => {});
      this[field] = null;
    }
    this._unsubscribeDeviceSynced?.();
    this._unsubscribeDiscovery?.();
    // These two hang off `document` and the shared connection rather than off
    // the element, so nothing detaches them on their own — a removed panel
    // would keep refetching the device list for the life of the page.
    if (this._missedEdgeUnwatch) {
      this._missedEdgeUnwatch();
      this._missedEdgeUnwatch = null;
    }
  }

  /**
   * Store a subscription in *field* from the moment it is asked for.
   *
   * The field holds the promise while the server answers, so a
   * `disconnectedCallback` that lands in between unsubscribes it instead of
   * finding nothing and leaving it alive on a detached panel. A failure puts
   * the field back and rethrows for the caller to log.
   */
  async _holdSubscription(field, subscribe) {
    const before = this[field];
    const pending = Promise.resolve(subscribe());
    this[field] = pending;
    let unsub;
    try {
      unsub = await pending;
    } catch (e) {
      if (this[field] === pending) this[field] = before;
      throw e;
    }
    if (this[field] === pending) this[field] = unsub;
    return unsub;
  }

  /**
   * Follow backend-side changes to the current device's buttons.
   *
   * A dynamic refresh — from the Sonos push signal, a navigation or the
   * refresh service — rewrites assignments in the store and pushes them to the
   * remote. Without this the panel keeps painting whatever it read when it
   * opened, so the device shows the new favourites while the panel still shows
   * the old ones until something forces a reload.
   */
  async _subscribeConfigChanged() {
    if (this._configChangedUnsub || !this._hass?.connection) return;
    if (!this._canSubscribeEvents()) return;
    try {
      await this._holdSubscription("_configChangedUnsub", () => this._hass.connection.subscribeEvents(
        (ev) => this._onConfigChanged(ev),
        "lizaip_config_config_changed",
      ));
    } catch (e) {
      // Live updates are a convenience; the refresh control still works.
      console.debug("[lizaIP] config_changed subscription failed:", e);
    }
  }

  /**
   * Follow the handshake, so a remote can change its own face while on screen.
   *
   * `config_changed` does not cover this: it only fires from a hello when the
   * dynamic bindings actually moved, and a device reporting its SKU for the
   * first time usually moves nothing. Without its own subscription the panel
   * would keep drawing the shipped default geometry until it was reopened.
   */
  async _subscribeDeviceHello() {
    if (this._helloUnsub || !this._hass?.connection) return;
    if (!this._canSubscribeEvents()) return;
    try {
      await this._holdSubscription("_helloUnsub", () => this._hass.connection.subscribeEvents(
        (ev) => this._onDeviceHello(ev),
        "lizaip_device_hello",
      ));
    } catch (e) {
      console.debug("[lizaIP] device_hello subscription failed:", e);
    }
  }

  async _onDeviceHello(ev) {
    if (!this._currentEntry || ev?.data?.entry_id !== this._currentEntry) return;
    if (this._loading) return;
    // A reconnect is often a reboot, which closes the log port.
    // Re-rendered only on a real change: every reconnect lands here, and the
    // usual case is a device whose model the backend already knew. Safe to run
    // mid-edit, unlike `_reloadFromBackend` — nothing the user has typed lives
    // in the blueprint, so there is no unflushed state to discard.
    if (await this._refreshBlueprint()) this._render();
  }

  /**
   * Whether the signed-in user administers Home Assistant.
   *
   * Only an explicit `is_admin: false` counts as "no". A `hass` without a user
   * on it is not evidence of anything, and guessing somebody is not an
   * administrator would hide controls from the one person who needs them. The
   * commands behind every gated control refuse the wrong caller anyway -- this
   * is about not offering what cannot be done, not about the boundary.
   */
  _isAdmin() {
    const user = this._hass?.user;
    return !user || user.is_admin !== false;
  }

  /**
   * Whether this user may subscribe to the integration's own events.
   *
   * Home Assistant reserves `subscribe_events` for administrators, so for
   * anybody else the call is refused and logged as an error on the way. The
   * subscriptions are a convenience either way -- every view they feed has a
   * refresh of its own -- so an assigned user is simply not asked to make a
   * request that cannot succeed.
   */
  _canSubscribeEvents() {
    return this._isAdmin();
  }

  /**
   * Follow the device list, which is now a per-user answer.
   *
   * A remote can be taken away from somebody while they are looking at it, or
   * handed to them while the panel is open, so the list cannot be a snapshot
   * taken at load. The backend re-sends the caller's own scoped list whenever
   * an assignment moves; here that becomes a repaint, and -- when the remote
   * being configured is the one that went away -- a fall back to the list.
   *
   * Availability is not its concern: `_onAvailabilityChanged` owns the badges
   * and arrives far more often.
   */
  async _subscribeDevices() {
    if (this._devicesUnsub || !this._hass?.connection) return;
    try {
      await this._holdSubscription("_devicesUnsub", () => this._hass.connection.subscribeMessage(
        (msg) => this._onDevicesChanged(msg),
        { type: "lizaip_config/subscribe_devices", language: this._uiLanguage() },
      ));
    } catch (e) {
      console.debug("[lizaIP] device subscription failed:", e);
    }
  }

  async _onDevicesChanged(msg) {
    const devices = msg?.devices;
    if (!Array.isArray(devices)) return;
    this._devices = devices;
    // Mid-load the route has not been resolved yet, so the check is deferred
    // rather than dropped: a remote revoked during a load would stay open.
    if (!this._initDone || this._loading) {
      this._scopeStale = true;
      return;
    }
    this._applyScope();
    this._render();
  }

  /**
   * Leave the open remote if the last device list no longer carries it.
   */
  _applyScope() {
    this._scopeStale = false;
    const open = this._currentEntry;
    if (!open || this._devices.some(d => d?.entry_id === open)) return;
    // The remote being configured is no longer the user's. Back to the
    // list, which is now either somebody else's remotes or the empty state.
    this._clearEntrySelection();
    this._routeNavigate?.(ROUTE_PREFIX);
  }

  _flushScope() {
    if (!this._scopeStale) return;
    this._applyScope();
    this._render();
  }

  /**
   * Follow the device's connection, so the online badge is not a snapshot.
   *
   * `_listDevices` runs once, during `_init`, and `available` is read from the
   * backend at that moment. A panel opened while Home Assistant was restarting,
   * or while the remote was reconnecting, went on showing *Offline* for a device
   * that had been back for hours — nothing refetched the list.
   *
   * Both edges matter, so this listens for the availability event rather than
   * the hello, which only fires on the way up.
   *
   * Subscribed *before* the list is fetched, not after. The other way round
   * leaves a window the width of the whole initial load in which a device can
   * connect unobserved: the snapshot says offline, and the event that would
   * have corrected it had no listener yet.
   */
  async _subscribeAvailability() {
    if (this._availabilityUnsub || !this._hass?.connection) return;
    if (!this._canSubscribeEvents()) return;
    try {
      await this._holdSubscription("_availabilityUnsub", () => this._hass.connection.subscribeEvents(
        (ev) => this._onAvailabilityChanged(ev),
        "lizaip_device_availability",
      ));
    } catch (e) {
      console.debug("[lizaIP] availability subscription failed:", e);
    }
  }

  /**
   * Follow the label registry, which `hass` does not carry.
   *
   * The other registries arrive on every `hass` update, so a label renamed in
   * another tab corrects itself. `_labels` is fetched once by `_init`, and
   * without this it would keep naming the label it was called when the panel
   * opened -- on the settings header, where `${_device.label_names}` is
   * previewed, and in the picker. The remote itself is never wrong: the
   * backend reads the live registry on each repaint. This is the editor
   * catching up with it.
   */
  async _subscribeLabelRegistry() {
    if (this._labelRegistryUnsub || !this._hass?.connection) return;
    try {
      await this._holdSubscription("_labelRegistryUnsub", () => this._hass.connection.subscribeEvents(
        () => this._onLabelRegistryChanged(),
        "label_registry_updated",
      ));
    } catch (e) {
      console.debug("[lizaIP] label_registry subscription failed:", e);
    }
  }

  async _onLabelRegistryChanged() {
    // The event says only that something moved, so the list is refetched
    // whole -- the same call `_init` makes, and the same shape.
    await this._loadLabels();
    if (this._initDone) this._render();
  }

  async _onAvailabilityChanged(ev) {    // Not filtered by `_currentEntry` the way the other two handlers are: every
    // remote is on the list, not just the selected one. A bare event with no
    // entry_id says nothing about any of them.
    const entryId = ev?.data?.entry_id;
    if (!entryId) return;

    // The event carries the new state, so a remote already on the list is
    // updated in place. Only what the event cannot answer goes back to the
    // backend: a remote the list has not learned about yet, an event without
    // a state, or a panel mid-load whose list is about to be replaced.
    const connected = ev.data.connected;
    const known = (this._devices || []).find(d => d?.entry_id === entryId);
    if (typeof connected !== "boolean" || !known || this._loading || !this._initDone) {
      await this._refreshAvailability();
      return;
    }
    // Tells a refetch already in flight that its answer predates this edge.
    this._availabilityEdges = (this._availabilityEdges || 0) + 1;
    if (Boolean(known.available) === connected) return;
    this._devices = this._devices.map(d => (d === known ? { ...d, available: connected } : d));
    this._render();
  }

  /**
   * Re-read the device list and repaint only if a badge would actually move.
   *
   * Every path that suspects it has missed an edge comes through here, so the
   * decision to repaint lives in one place. Repainting unconditionally would
   * be wrong on the busy paths: the tab-visibility and reconnect hooks below
   * fire on ordinary use, and a re-render mid-edit for no reason is a worse
   * bug than the stale badge this is fixing.
   */
  async _refreshAvailability() {
    // Mid-load the list is about to be replaced anyway, and `_loadAll` does not
    // fetch it — so the edge is remembered rather than dropped, and flushed
    // once the load that displaced it is done.
    if (this._loading || !this._initDone) {
      this._availabilityStale = true;
      return;
    }
    const edgesBefore = this._availabilityEdges || 0;
    const devices = await this._fetchDevices();
    // A failed refetch is not evidence that every remote went away.
    if (!devices) return;
    // An edge applied while this was in flight is newer than the answer, which
    // would otherwise put the badge back. Ask again instead.
    if ((this._availabilityEdges || 0) !== edgesBefore) {
      await this._refreshAvailability();
      return;
    }

    const before = this._availabilityKey(this._devices);
    this._devices = devices;
    if (this._availabilityKey(devices) !== before) this._render();
  }

  _availabilityKey(devices) {
    return (devices || []).map(d => `${d?.entry_id}:${d?.available ? 1 : 0}`).join(",");
  }

  /** Apply an edge that arrived while the panel was busy. */
  _flushAvailability() {
    if (!this._availabilityStale) return;
    this._availabilityStale = false;
    this._refreshAvailability();
  }

  /**
   * Catch up on edges that were never delivered at all.
   *
   * The event is the only thing correcting the badge, so anything that stops it
   * reaching us freezes the badge permanently — there is no second delivery and
   * no periodic poll. Two ordinary situations do exactly that:
   *
   * * Home Assistant's frontend connection drops and re-establishes. It
   *   resubscribes on its own, but whatever the device did in between is gone.
   * * The tab is backgrounded — a phone left overnight — and the browser stops
   *   servicing it. It comes back showing yesterday's badge.
   *
   * Both end with a moment where the panel is live again and its list is not,
   * which is precisely when to ask once. Cheap, and silent unless a badge moved.
   */
  _watchForMissedEdges() {
    if (this._missedEdgeUnwatch) return;
    const catchUp = () => {
      if (document.visibilityState === "hidden") return;
      this._refreshAvailability();
    };
    document.addEventListener("visibilitychange", catchUp);

    let dropReady = () => {};
    try {
      const conn = this._hass?.connection;
      if (conn?.addEventListener) {
        conn.addEventListener("ready", catchUp);
        dropReady = () => { try { conn.removeEventListener("ready", catchUp); } catch (e) {} };
      }
    } catch (e) {
      console.debug("[lizaIP] connection-ready hook unavailable:", e);
    }

    this._missedEdgeUnwatch = () => {
      document.removeEventListener("visibilitychange", catchUp);
      dropReady();
    };
  }

  async _onConfigChanged(ev) {
    // The event carries only `entry_id` (and `order_only`); the reload below
    // reads everything else from the backend.
    if (!this._currentEntry || ev?.data?.entry_id !== this._currentEntry) return;
    if (this._loading) return;

    // A page add/delete/reorder fires this event from the backend *before* it
    // answers the request that caused it, so the handler would otherwise run
    // against a _currentPageIdx that is about to change: its _loadAssignments
    // would resolve after the operation had already switched pages and publish
    // the previous page's buttons as the new page's. Dropped rather than
    // deferred — the operation reloads everything it touches and renders
    // itself, so there is nothing left for a deferred reload to apply.
    //
    // Except a dynamic refresh, which is a change of its own rather than an echo
    // of the operation: adding a page makes the Table of contents fill a slot for
    // it, and dropping that left its cached buttons -- and so its link to the
    // new page -- stale until a reload. It is applied once the operation ends.
    if (this._pageOpInFlight) {
      if (ev?.data?.refreshed) this._refreshAfterPageOp = true;
      return;
    }

    // Our own saves come back to us: `ws_save_actions` and
    // `ws_save_assignments` both fire this event, so every autosave arrives
    // here a round-trip later. Answering it with `_render()` is what made the
    // action editor uneditable — a full render replaces the shadow root and
    // `_mountEditor` builds a *new*, collapsed `ha-automation-action`, so the
    // editor was torn down roughly half a second after every keystroke.
    //
    // The old guard (`this._autoSaveTimer`) could not catch this. The timer is
    // set to null when it *fires*, before `_globalSave` is even called, so it
    // is already null by the time the echo lands. `_markSelfSave` closes that
    // gap by anchoring the window on the save itself, on both sides of the
    // round-trip.
    if (Date.now() < this._selfSaveEchoUntil) return;

    // A genuine external change — a Sonos push refresh, another browser tab —
    // while the user is mid-edit. Deferred rather than dropped, and deferred
    // rather than applied: `_reloadFromBackend` replaces `this._assignments`
    // wholesale, so applying it now would discard edits the debounced save has
    // not flushed yet, on top of destroying the editor.
    if (this._isEditingLive()) {
      this._pendingConfigReload = true;
      return;
    }

    await this._reloadFromBackend();
  }

  /**
   * Is there an editor on screen that a full re-render would destroy?
   *
   * Deliberately broad. `_autoSaveTimer` means keystrokes are still unflushed;
   * a selected button means the config card — and its `ha-automation-action` —
   * is mounted; an expanded action row is the Actions tab's equivalent. The
   * cost of a false positive is a refresh delayed until the user closes the
   * editor, which `_flushPendingConfigReload` then applies.
   */
  _isEditingLive() {
    if (this._autoSaveTimer) return true;
    // A save that has started but not landed is just as unsafe as an unflushed
    // keystroke: the backend does not hold the edit yet, so a reload would read
    // the pre-edit state back over it and the change would vanish. The flush
    // sites hand back a promise for exactly this, but most of them cannot await
    // it, so the in-flight save is tracked here instead of at each call site.
    if (this._saveInFlight) return true;
    return this._selectedButtonIdx >= 0;
  }

  /**
   * Apply a deferred external change now that nothing is being edited.
   *
   * Called from every path that closes an editor. Safe to call unconditionally:
   * it is a no-op unless something was actually deferred.
   */
  _flushPendingConfigReload() {
    if (!this._pendingConfigReload || this._isEditingLive() || this._loading) return;
    this._reloadFromBackend();
  }

  async _reloadFromBackend() {
    // Nothing to reload against once the user is back on the device list, and
    // the loaders would ask the backend for a null entry_id. `_goBack` leaves
    // the flag set on purpose — `_selectDevice` is what resets it — so this is
    // where the dangling request is dropped.
    if (!this._currentEntry) {
      this._pendingConfigReload = false;
      return;
    }
    // Any reload satisfies a deferred one, whatever asked for it.
    this._pendingConfigReload = false;
    try {
      // Inactive thumbnails are drawn entirely from _pageCache, so the map is
      // updated entry by entry as the reload answers rather than dropped up
      // front: a render landing mid-reload would otherwise draw every other
      // page as empty. `refresh` is what still makes a backend-side change to
      // a page the user is not looking at show up — it re-reads instead of
      // trusting the entry it is about to replace.
      //
      // The face can change under an open panel — a device that reports its SKU
      // for the first time is answered with the default geometry until then —
      // and this is the one path every external change funnels through. Cheap
      // because `_refreshBlueprint` only reports a change when there is one;
      // the `_render` below is happening regardless. Read alongside the
      // assignments rather than after them: neither depends on the other, and
      // the render waits for both. The assignment reads keep their own guards
      // against an answer for a page that is no longer current.
      //
      // The page list first: a part the pagination added while the panel was
      // open is only in the backend's list, so the link to it leads nowhere.
      await this._loadPages(true);
      await Promise.all([
        (async () => {
          await this._loadAssignments();
          await this._loadGlobalUsage(true);
        })(),
        this._refreshBlueprint(),
      ]);
      this._render();
    } catch (e) {
      // The panel is now showing config it knows to be stale. Put the request
      // back so the next flush point retries it, rather than leaving the user
      // to notice and hit refresh themselves.
      this._pendingConfigReload = true;
      console.debug("[lizaIP] config_changed reload failed:", e);
    }
  }

  set hass(hass) {
    this._hass = hass;
    if (!hass) return;
    if (this._editorEl) this._editorEl.hass = this._editorHass();
    // Panels of other integrations shown inside this one follow Home
    // Assistant as they would in a panel of their own.
    for (const el of this._embeddedPanels || []) el.hass = hass;
    if (!this._initialized) {
      this._initialized = true;
      this._lastThemeMode = this._getThemeMode();
      this._init();
    } else if (this._loading) {
      return;
    } else {
      const mode = this._getThemeMode();
      if (this._lastThemeMode !== mode) {
        this._lastThemeMode = mode;
        this._render();
        // An open dialog is not part of the render, and its pictures still
        // ask for the other mode: white marks on a page that just went white.
        this._applyDeviceUrls();
      }
    }
    if (!this._loading) {
      this._refreshVariables?.();
      this._refreshSVGIcons();
      this._refreshBatteryPill?.();
    }
  }
  set narrow(n) { this._narrow = n; }
  set panel(p) { this._panel = p; }
  /**
   * Home Assistant's router, telling the panel where the browser is.
   *
   * Assigned on every location change under `/lizaip/**`, which is how Back,
   * Forward, a pasted URL and the sidebar entry all reach the panel -- a
   * custom panel is never torn down and rebuilt for a path within itself.
   *
   * Ignored until the first load has finished: `_init` reads the location for
   * itself, and an assignment arriving mid-init would race the staged
   * resolution it is doing. `_routeNavigate` recognises the path the panel
   * wrote itself, which is what the `location-changed` event in `_syncRoute`
   * causes to be echoed back here.
   */
  set route(r) {
    this._route = r;
    if (!this._initDone) return;
    const prefix = r?.prefix ?? ROUTE_PREFIX;
    this._routeNavigate(`${prefix}${r?.path ?? ""}`);
  }

  /**
   * Home Assistant's entry for the Devel panel, when `lizaip_devel` is
   * installed and the user may use it: its commands are administrators-only,
   * so for anyone else the tab would be a row of "unauthorized".
   */
  _develPanel() {
    if (!this._isAdmin()) return null;
    const panel = this._hass?.panels?.[DEVEL_PANEL];
    return panel?.config?._panel_custom?.name ? panel : null;
  }

  /** Keep *el*, another integration's panel shown here, following `hass`. */
  _embedPanel(el) {
    (this._embeddedPanels ||= new Set()).add(el);
  }

  /** `{name, url}` of the Devel panel's element, as `lizaip_devel/info` says. */
  async _develElementInfo(panel) {
    if (!this._develInfo) {
      try {
        const info = await this._hass.callWS({ type: "lizaip_devel/info" });
        if (info?.element && info?.module_url) {
          this._develInfo = { name: info.element, url: info.module_url, badge: info.badge_element || null };
        }
      } catch (e) { /* the panel's own entry says */ }
    }
    if (this._develInfo) return this._develInfo;
    const custom = panel.config._panel_custom;
    return { name: custom.name, url: custom.module_url || custom.js_url };
  }

  _htmlDevelView() {
    const panel = this._develPanel();
    const title = this._esc(panel?.title || "Devel");
    const failed = this._develError
      ? `<p class="hint-text">${this._esc(this._t("embedded_panel_failed", { name: panel?.title || "Devel" }))}
           <a href="/${this._esc(panel?.url_path || DEVEL_PANEL)}">${title}</a></p>`
      : "";
    return `
      <div class="devel-view" role="region" aria-label="${title}">
        ${failed}<div class="embedded-host devel-host"></div>
      </div>`;
  }

  /**
   * Put the Devel panel into *host*: one element for the life of the view,
   * its module loaded the first time, and the selected remote handed over.
   */
  _mountDevelHost() {
    const host = this.shadowRoot.querySelector(".devel-host");
    if (host) this._mountDevel(host);
  }

  /** Load the Devel panel's module; its `{name, url, badge}`, or null. */
  async _loadDevel() {
    const panel = this._develPanel();
    if (!panel) return null;
    try {
      const info = await this._develElementInfo(panel);
      if (!customElements.get(info.name)) {
        await import(info.url);
        await customElements.whenDefined(info.name);
      }
      return info;
    } catch (e) {
      console.warn("[lizaIP] Devel could not be loaded:", e);
      if (!this._develError) { this._develError = true; this._render(); }
      return null;
    }
  }

  /** The one Devel panel element, following the selected remote. */
  async _develElement() {
    const info = await this._loadDevel();
    if (!info) return null;
    if (!this._develEl) {
      this._develEl = document.createElement(info.name);
      this._embedPanel(this._develEl);
    }
    const el = this._develEl;
    el.hass = this._hass;
    el.narrow = !!this.narrow;
    el.embedded = true;
    el.entryId = this._currentEntry;
    return el;
  }

  async _mountDevel(host) {
    const el = await this._develElement();
    if (!el || !host.isConnected) return;
    if (el.parentNode !== host) host.appendChild(el);
  }

  /**
   * The Devel panel's memory meters, right of the remote's name. The same
   * element across renders, so its readings and its poll carry on.
   */
  async _mountDevelBadge() {
    if (!this.shadowRoot?.querySelector(".toolbar-devel")) return;
    const info = await this._loadDevel();
    if (!info?.badge) return;
    await customElements.whenDefined(info.badge);
    if (!this._develBadgeEl) {
      this._develBadgeEl = document.createElement(info.badge);
      this._embedPanel(this._develBadgeEl);
    }
    const el = this._develBadgeEl;
    el.hass = this._hass;
    el.narrow = !!this.narrow;
    el.entryId = this._currentEntry;
    // Looked up again: a render while the module loaded replaced the slot.
    const slot = this.shadowRoot?.querySelector(".toolbar-devel");
    if (slot && el.parentNode !== slot) slot.appendChild(el);
  }

  /** Run a template's routine in the Devel panel, in the add-page dialog. */
  async _runDevelTemplateAction(action, meta, ctx) {
    const el = await this._develElement();
    if (!el?.runTemplateAction?.(action, this, meta, ctx)) ctx?.close?.();
  }

  /**
   * Boot the panel, once at a time.
   *
   * `connectedCallback` and the `hass` setter can both reach here before
   * either has finished, and the loads they start share one set of page
   * fields: a reply from the superseded boot would land on the other's page
   * and be cached under its id. A second call joins the first instead.
   */
  async _init() {
    if (this._initPromise) return this._initPromise;
    this._initPromise = this._initOnce();
    try {
      await this._initPromise;
    } finally {
      this._initPromise = null;
    }
  }

  async _initOnce() {
    try {
      console.log("[lizaIP] _init starting...");
      this._initDone = false;
      // The address bar is wherever the navigation that brought us here left
      // it, not what this element last wrote. Cleared so the render at the
      // end of `_init` writes the restored path, not its own stale copy.
      this._lastRoutePath = null;
      // The loaders below are not awaited, so one can render before the route
      // is read. That render syncs a bare `/lizaip`, which `_routeRemember`
      // reads as "forget" -- wiping the memory `_routeRequested` needs.
      this._routeBooting = true;
      // Before anything is fetched, so no edge falls into the gap between the
      // list being read and the listener existing. The handler defers whatever
      // arrives before `_initDone`, and the flush at the end applies it.
      await this._subscribeAvailability();
      await this._subscribeDevices();
      await this._subscribeDiscovery();
      this._watchForMissedEdges();
      // The static half: tables that belong to the build or to Home Assistant
      // rather than to any remote, so they cannot have moved. `_init` runs on
      // every re-attach, and refetching them bought a dozen round trips.
      if (!this._staticLoaded) {
        this._staticLoaded = true;
        this._loadHaComponents();
        this._fetchServiceIcons();
        this._loadIconDefaults();
        this._loadInternalCommands();
        // Extra icon sets live in the browser; imgserv needs their shapes.
        syncCustomIcons(this._hass);
      }
      // One round-trip, not three. These three fetches share no state and no
      // ordering: each writes its own field and swallows its own failure, so
      // running them in sequence bought nothing and cost two extra serialised
      // round-trips before anything — the blueprint, the device list, every
      // button image — could start loading.
      //
      // `_loadSliderControls` is still awaited here rather than left to float:
      // the entity picker's domain filter and the capability <select> cannot
      // render correctly without the table. Awaiting it *alongside* the others
      // keeps that guarantee while making it free — the cost is now the slowest
      // of the group rather than their sum.
      //
      // `_loadButtonTooltips` is awaited for the same reason: the first render
      // prints button names, and `_getButtonTooltip` degrades to a title-cased
      // key until the table arrives. Unawaited, a fresh panel would flash the
      // bare key wording and only then settle on the translated one.
      // `_loadLabels` likewise: a label-targeted button is named after its
      // label, and would flash its entity's name until the registry landed.
      //
      // Unlike the four above, which are deliberately not awaited at all
      // because nothing in the first render depends on them.
      //
      // The slider table is the integration's own capability map, fixed for
      // the build. The other four answer to things outside the panel, and
      // `disconnectedCallback` drops the subscriptions that reported them.
      await Promise.all([
        this._sliderControlsLoaded ? null : Promise.resolve(this._loadSliderControls()).then(() => {
          this._sliderControlsLoaded = true;
        }),
        this._loadButtonTooltips(),
        this._loadLabels(),
        this._loadBlueprint(),
        this._listDevices(),
      ]);
      // Not awaited: only the ⋮ menu reads it, and that opens on a click.
      this._loadAssignablePeople?.()?.catch(() => {});
      console.log("[lizaIP] blueprint:", this._blueprint?.name, "buttons:", this._blueprint?.buttons?.length);
      console.log("[lizaIP] devices:", this._devices?.length, this._devices);

      // Where the browser is pointing, or -- on a bare `/lizaip` -- where this
      // session last was. Resolved in levels, each falling back to the nearest
      // one that still exists; the render below writes the corrected path.
      //
      // Read after `_listDevices`, awaited by here: an entry cannot be
      // checked against a device list that has not arrived.
      const requested = this._routeRequested();
      // `_routeApply` is given `load: false` because `_loadAll` is called
      // here explicitly -- going through `_selectDevice` would reset the very
      // fields the route is about to set.
      // A remote waiting on the network is the one thing the device list has
      // that a remote's own pages do not, so nothing opens over it -- not the
      // path this session left behind, and not the single remote that would
      // otherwise be opened straight onto.
      //
      // Awaited rather than read, because subscribing resolves before the
      // snapshot of flows already in progress arrives.
      await this._discoveryOpened;
      const pending = !!this._discovered?.().length;
      // Home Assistant re-attaches this element rather than building a new
      // one, so a remote opened before the panel was last left is still the
      // current entry here, and skipping the route below would leave it open.
      if (pending) this._clearEntrySelection();
      const landed = pending ? false : await this._routeApply(requested, { load: false });
      if (landed) {
        await this._loadAll();
      } else if (this._devices.length === 1 && !pending) {
        // A single remote has no list worth showing, so the panel opens on it
        // whatever the URL said. An unknown entry in the URL lands here too,
        // which is the intended fallback rather than an accident of ordering.
        //
        // Unless one has been found: then the list is the only place the new
        // remote can be added from, and opening over it would hide the one
        // thing the user has come back to the panel for.
        this._currentEntry = this._devices[0].entry_id;
        await this._loadAll();
      }

      // Opening onto a tab is an entry too, and `_switchTab` never runs for
      // it. Without this the settings render over no fonts, the actions tab
      // over no usage counts.
      this._routeEnterTab();
      console.log("[lizaIP] _init done, currentEntry:", this._currentEntry, "pages:", this._pages?.length);
      this._routeBooting = false;
      this._render();
      // Detached while booting: nothing would drop these until the next
      // disconnect, and a re-attach runs `_init` again, which subscribes them.
      if (this.isConnected !== false) {
        this._subscribeConfigChanged();
        this._subscribeDeviceHello();
        this._subscribeLabelRegistry();
        this._subscribeDeviceSynced?.();
      }
      this._initDone = true;
      this._flushAvailability();
      this._flushScope();
    } catch (e) {
      console.error("[lizaIP] _init failed:", e);
      this._routeBooting = false;
      // This replaces the whole shadow tree, so no --liza-* token resolves
      // here. No literal red clears 1.4.3 on both themes, so the theme's own
      // body colour is used and the label carries the error (1.4.1).
      this.shadowRoot.innerHTML = `<p style="padding:16px;color:var(--primary-text-color,#212121);"><strong>lizaIP panel error:</strong> ${this._esc(String(e && e.message || e))}</p>`;
    }
  }

  // =================== PROPERTIES ===================
  // `0` is not a legal page_id (PROTOCOL.md §3 — reserved to mean "no page"),
  // so return null when there is no current page rather than a bogus id.
  get _currentPageId() { return this._pages[this._currentPageIdx]?.id ?? null; }
  get _selectedButton() {
    if (this._selectedButtonIdx < 0 || !this._blueprint) return null;
    return this._blueprint.buttons[this._selectedButtonIdx] || null;
  }

  // =================== EDIT SLOT ===================
  // Where an edit to `key` currently lands: the page's own assignment map, or
  // the override table nested under the context button.
  //
  // Every read and write of the *selected* button's record goes through these
  // three, so "am I editing a default or an override?" is answered in one
  // place. The alternative — each call site testing `_contextKey` for itself —
  // is the same shape of mistake that shipped three bugs on this branch, where
  // one rule lived in two implementations and they disagreed.
  //
  // A key with no nested form (a grid button, either slider) always lands in
  // the page map, whatever the context is. That is the same scoping guard
  // `resolve_fixed_action` needs on the other side, and for the same reason:
  // these take any key.

  // The container holding `key`'s record, or null when the context is set but
  // its button has gone (a page switch mid-edit, an unassign-all).
  _editContainer(key, { create = false } = {}) {
    const contextKey = this._liveContextKey();
    if (!contextKey || !OVERRIDABLE_FIXED_BUTTONS.has(key)) return this._assignments;
    const ctx = this._assignments[contextKey];
    if (!ctx) return null;
    if (!ctx.overrides) {
      if (!create) return null;
      // Created lazily, on the first write only. An empty table is dropped by
      // both writers before it can reach disk, so a stray one here is harmless
      // — but not creating it on a read keeps `hasOverride` honest about what
      // the user has actually configured.
      ctx.overrides = {};
    }
    return ctx.overrides;
  }

  // The record being edited for `key`, or undefined. Read-only: opening a card
  // must never write, which is what stops merely selecting a fixed button under
  // a context from creating an override the user did not ask for.
  _editAssign(key) {
    return this._editContainer(key)?.[key];
  }

  // The record being edited for `key`, created if absent. The write path.
  _editAssignEnsure(key) {
    const container = this._editContainer(key, { create: true });
    if (!container) return {};
    return container[key] || (container[key] = {});
  }

  // Drop the record entirely, and prune an override table that empties with it
  // — deletion is the spelling of "inherited", so a table left behind holding
  // nothing would make `hasOverride` claim an override that is not there.
  _editAssignDelete(key) {
    const container = this._editContainer(key);
    if (!container) return;
    delete container[key];
    const contextKey = this._liveContextKey();
    const ctx = contextKey ? this._assignments[contextKey] : null;
    if (ctx?.overrides && Object.keys(ctx.overrides).length === 0) delete ctx.overrides;
  }

  // Is the selected button currently being edited as an override rather than as
  // its own page default? The question the card header and the ✕ both ask.
  _editingOverride(key) {
    return !!this._liveContextKey() && OVERRIDABLE_FIXED_BUTTONS.has(key);
  }

  // The context, but only if it is still one.
  //
  // `_contextKey` records a choice the user made, and the button under it can
  // stop qualifying while it is held: its action can be cleared, its whole
  // record can be unassigned. The staleness test is `_mayBeContext` itself
  // rather than a second predicate, because a second predicate is how this
  // branch produced three bugs — and `_mayBeContext` already answers for a
  // missing record and a blank one alike.
  //
  // The bug this closes: clearing the context button's action left its record
  // behind, so the edit slot still found it, created an override table under it
  // and persisted an override onto a button `_record_selection` can never
  // select. It saved, it showed in the card as configured, and it could never
  // fire. `_editContainer`'s existing guard did not catch it because the record
  // had not gone — it had merely stopped meaning anything.
  //
  // The overrides themselves are deliberately left in place. The store keeps an
  // overrides-only button for exactly this reason: clearing an action and
  // picking another must not destroy the overrides hanging off it. Re-assigning
  // makes this context live again and they work as they did.
  _liveContextKey() {
    return this._contextKey && this._mayBeContext(this._contextKey)
      ? this._contextKey
      : null;
  }

  // =================== DISPLAY SLOT ===================
  // There isn't one, deliberately. The face reads `_editAssign` directly, the
  // same slot the card reads, so "what is configured for this key right now" has
  // one owner rather than a display copy that can drift from the edit copy.
  //
  // A read-side twin of `resolve_fixed_action` was written here first — the face
  // showing what a *press* would do, falling back to the page default when the
  // context declares no override. It was wrong for this surface: the card offers
  // that same slot as empty, so the face was drawing a configured-looking tile
  // for a slot with nothing in it. The face is a config view; `_faceMark`'s
  // `inheritable` is where "and this one falls back to the page default" is said.

  // Forget a context that has stopped qualifying, so the face and the card stop
  // showing a selection that no longer exists. The edit slot is already safe
  // without this — it reads through `_liveContextKey` — but leaving the stale
  // key set would keep the grid button highlighted and the card in override
  // mode, which is the panel telling the user something untrue.
  _revalidateContext() {
    this._contextKey = this._liveContextKey();
  }

  // May this button become the context whose overrides are edited? One owner,
  // called by every site that sets `_contextKey`, so they cannot drift.
  //
  // A grid button, and *configured*: an override says "when this button is the
  // selection, the fixed controls do something else", and a blank button is
  // never the selection — `_record_selection` only records a button it
  // dispatched an action for. Offering overrides on a blank button would build
  // config that can never fire, and light the face up for a button that does
  // nothing.
  //
  // A button carrying *only* an override table is blank by this test, and that
  // is deliberate rather than an oversight. The store keeps such a button so
  // that clearing an action does not silently destroy the overrides hanging off
  // it, which is a question about preserving data; this is a question about
  // behaviour, and the backend's `may_be_context` answers it the same way.
  _mayBeContext(key) {
    return isGridBtn(key) && isConfigured(this._assignments?.[key]);
  }

  // =================== INTERACTIONS ===================
  // A pick from the device list always opens the Pages tab. Not part of
  // `_selectDevice`: a deep link and a restore go through it and keep their tab.
  _openDevice(entryId) {
    this._activeTab = TAB.PAGES;
    return this._selectDevice(entryId);
  }

  _selectDevice(entryId) {
    // Two quick clicks on the list used to run two loads into the same
    // fields, whichever answered last winning. Each selection now waits for
    // the one before it, and only the latest one draws.
    const token = (this._selectDeviceToken || 0) + 1;
    this._selectDeviceToken = token;
    this._currentEntry = entryId;
    this._resetEntryState();
    this._loading = true;
    const prior = this._selectDeviceLoad;
    const start = () => {
      if (token !== this._selectDeviceToken) return null;
      // The superseded load has written its remote's data meanwhile.
      if (prior) this._resetEntryState();
      return this._loadAll();
    };
    // Returned, not just started: a caller that has *changed* the device's
    // configuration -- a restore -- has to know when the screen it is
    // describing is actually the restored one.
    const load = (prior ? prior.then(start) : Promise.resolve(start()))
      .then(() => {
        if (token !== this._selectDeviceToken) return;
        this._loading = false;
        if (this._develEl) this._develEl.entryId = this._currentEntry;
        if (this._develBadgeEl) this._develBadgeEl.entryId = this._currentEntry;
        this._render();
        // `_loadAll` fetches the selected remote's config, not the device list,
        // so an edge that arrived during the switch is still unapplied here.
        this._flushAvailability();
        this._flushScope();
      })
      .catch((e) => {
        if (token !== this._selectDeviceToken) return;
        console.error("[lizaIP] loading the remote failed:", e);
        this._toast(this._t("remote_load_failed", { error: this._wsErrorText(e) }));
      })
      .finally(() => {
        if (token !== this._selectDeviceToken) return;
        this._loading = false;
        this._selectDeviceLoad = null;
      });
    this._selectDeviceLoad = load;
    return load;
  }

  /** Forget everything that belonged to the remote being left. */
  _resetEntryState() {
    this._actions = [];
    this._editingActionIdx = -1;
    this._selectedButtonIdx = -1;
    this._contextKey = null;
    this._pageTitleSelected = false;
    this._editorEl = null;
    this._pageCache = {};
    this._globalUsageDetails = {};
    // The incoming device's pages have not been scanned yet, and the flag the
    // outgoing one left behind describes a page set that is no longer loaded.
    this._usageScanComplete = false;
    // Both belong to the device being left: the window marks a save *we* made
    // on it, and the deferral a change to it. Neither says anything about the
    // device being selected, and keeping them would suppress or misapply its
    // first events.
    this._selfSaveEchoUntil = 0;
    this._pendingConfigReload = false;
    this._sequence = [];
    this._pagesEditMode = false;
    this._pages = [];
    this._assignments = {};
    this._currentPageIdx = 0;
  }

  _goBack() {
    this._clearEntrySelection();
    this._render();
  }

  /**
   * Leave the remote that was open, without drawing anything.
   *
   * Split out of `_goBack` because a boot that finds a remote waiting has to
   * do the same thing: the element survives Home Assistant re-attaching the
   * panel, and with it whichever remote was open last.
   */
  _clearEntrySelection() {
    this._flushAutoSave();
    this._currentEntry = null;
    // Supersedes a load still in flight, as a newer selection does; its
    // `_selectDevice` then leaves `_loading` to us.
    this._selectDeviceToken = (this._selectDeviceToken || 0) + 1;
    this._loading = false;
    this._editingActionIdx = -1;
    this._selectedButtonIdx = -1;
    this._contextKey = null;
    this._pageTitleSelected = false;
    this._editorEl = null;
  }

  _switchTab(tab) {
    this._flushAutoSave();
    this._activeTab = tab;
    if (tab === TAB.PAGES) {
      this._editingActionIdx = -1;
    } else if (tab === TAB.DEVEL) {
      this._develError = false;
    } else if (tab === TAB.SETTINGS) {
      this._enterSettingsTab();
    }
    this._editorEl = null;
    this._render();
    this._flushPendingConfigReload();
  }

  async _navigateToButton(pageIdx, buttonKey) {
    if (pageIdx !== this._currentPageIdx) {
      await this._switchPageTo(pageIdx);
    }
    const btnIdx = this._blueprint.buttons.findIndex(b => b.key === buttonKey);
    if (btnIdx < 0) return;
    this._activeTab = TAB.PAGES;
    this._editingActionIdx = -1;
    this._selectedButtonIdx = btnIdx;
    // Same reset `_selectButton` does, for the same reason: the card this
    // opens replaces Page Settings.
    this._pageTitleSelected = false;
    const btn = this._blueprint.buttons[btnIdx];
    // Arrived at from the usage list, which only ever names page defaults —
    // an override belongs to a grid button, not to a page slot — so this drops
    // any context rather than navigating into a nested state nothing linked to.
    this._contextKey = this._mayBeContext(btn.key) ? btn.key : null;
    const assign = this._editAssign(btn.key);
    this._sequence = this._cycleSequence(assign, btn.key);
    this._editorEl = null;
    this._render();
  }

  _selectButton(idx) {
    this._flushAutoSave();
    // The title row belongs to the Page Settings card, which this click is
    // about to replace. Left set, deselecting the button later would reopen
    // Page Settings already spelled out — a title row nobody asked for, from a
    // click two gestures ago.
    this._pageTitleSelected = false;
    const closing = this._selectedButtonIdx === idx;
    // Captured before the render that destroys it: the shape or row you
    // pressed is where focus belongs again once the card closes.
    if (!closing) this._a11yRememberTrigger();
    if (closing) {
      this._selectedButtonIdx = -1;
      this._editorEl = null;
      this._sequence = [];
      // Re-clicking the context button deselects it *and* drops the context —
      // one gesture, because the two were set by one gesture. Deselecting a
      // fixed button leaves the context alone, so you can edit one override
      // after another without re-selecting the grid button each time.
      if (this._blueprint?.buttons[idx]?.key === this._contextKey) this._contextKey = null;
    } else {
      this._selectedButtonIdx = idx;
      const btn = this._blueprint.buttons[idx];
      // Clicking a grid button makes it the context, if it may be one. Clicking
      // a fixed button leaves the context exactly where it is — that survival
      // is what makes the nested state reachable at all.
      //
      // An unconfigured grid button clears the context rather than leaving the
      // previous one standing: it cannot be a context itself, and keeping the
      // old one would leave the face marked for a button you are no longer
      // looking at.
      if (isGridBtn(btn.key)) this._contextKey = this._mayBeContext(btn.key) ? btn.key : null;
      // Read through the edit slot, not `this._assignments[key]`: under a
      // context an override's steps do not live there, and loading the page
      // default into the editor would show the wrong config and then overwrite
      // the override with it on the first keystroke.
      const assign = this._editAssign(btn.key);
      this._sequence = this._cycleSequence(assign, btn.key);
      this._editorEl = null;
    }
    this._render();
    const btnName = this._a11yButtonName(this._blueprint?.buttons[idx]?.key);
    this._a11yEditorToggled(
      this._selectedButtonIdx >= 0,
      this._tNamed("a11y_editing", btnName),
      this._tNamed("a11y_editor_closed", btnName),
    );
    // Deselecting closes the config card, which is the moment an external
    // change deferred during the edit can safely land. A no-op when a button is
    // still selected — `_isEditingLive` says so.
    this._flushPendingConfigReload();
  }

  /**
   * What the add button says.
   *
   * Split out of the injector because it is the whole decision and the
   * injector around it needs a live shadow root to run at all.
   *
   * "Press", not "action", once the button cycles. The list above is a list of
   * presses -- that is what the card calls them, what the chips count and what
   * the appearance rows are titled -- and an action is only how one is built.
   * "Next" because this always appends: the new press runs after every press
   * already there, which is the one thing a user cannot tell from a control
   * that just says "add". A long touch is a different gesture rather than a
   * further press, so it never reaches the cycling wording.
   */
  _addActionLabelKey({ isLong, cycling }) {
    if (cycling) return "toggle_add_press";
    return isLong ? "add_longtouch_action" : "add_click_action";
  }

  /**
   * Whether the add button is offered at all.
   *
   * Two separate reasons to show it, and they do not overlap: a button with no
   * action needs its first one, and a cycling button can always take another
   * press. Everything in between is the cap -- a second action on a button
   * that runs one would never fire, so offering it would be a lie.
   */
  _addActionVisible({ hasAction, cycling }) {
    return !hasAction || !!cycling;
  }

  // =================== RENDERING ===================
  /**
   * Replace the view, leaving an open window and the guide drawer standing.
   * Detached, a dialog drops out of the top layer and HA's has to be closed
   * and reopened, which the user sees as the window flickering.
   */
  _writeView(html) {
    const sr = this.shadowRoot;
    const keep = [...(sr.children || [])].filter((n) => n.matches?.(".add-page-overlay, .guide-drawer"));
    if (!keep.length) {
      sr.innerHTML = html;
      return;
    }
    for (const n of [...sr.childNodes]) if (!keep.includes(n)) n.remove();
    const tpl = document.createElement("template");
    tpl.innerHTML = html;
    sr.insertBefore(document.importNode(tpl.content, true), keep[0]);
  }

  /** Whether an HA picker popup is open: a render re-parents it, leaving it
   *  narrow and empty. One removed while open never reports closing, so a
   *  detached picker no longer counts. */
  _pickerOpen() {
    for (const picker of this._openPickers) {
      if (!picker.isConnected) this._openPickers.delete(picker);
    }
    return this._openPickers.size > 0;
  }

  _onPickerClosed(e) {
    this._openPickers.delete(e.composedPath()[0]);
    if (this._pendingRender && !this._pickerOpen()) this._render();
  }

  _render() {
    if (this._pickerOpen()) {
      this._pendingRender = true;
      return;
    }
    this._pendingRender = false;
    try {
      // What this render reads is what the next variable answers may redraw.
      if (this._variables) this._variables.drawn = new Set();
      // Every render replaces the shadow tree wholesale, so the icon pass's
      // record of which entities are on screen describes markup that is about
      // to stop existing.
      this._invalidateFaceCaches();
      // 3.1.2 Language of Parts. The panel ships five languages and falls back
      // to English for the rest, while Home Assistant sets <html lang> from the
      // user's own locale -- so on a Dutch or Polish install the English text
      // here is a part in a different language from the page around it.
      // Declared on the host, which the shadow tree inherits from.
      const lang = this._lang?.();
      if (lang && this.getAttribute("lang") !== lang) this.setAttribute("lang", lang);
      // Lets the stylesheet put the remote's black screen behind every
      // preview, which only a dark page can show without a hole in the card.
      this.classList.toggle("liza-dark", this._getThemeMode() === "dark");
      // The tile menu is transient and `innerHTML` below would strip the node
      // while leaving the panel holding a reference to it and a live keydown
      // listener on the window. Closed here rather than at each caller, since
      // every path that changes the face renders.
      this._closeFaceMenu?.();
      const pagesList = this.shadowRoot?.querySelector(".pages-list");
      const pagesScroll = pagesList?.scrollLeft || 0;
      // Rewriting `innerHTML` empties the host for an instant, and a scroller
      // that suddenly has nothing in it is clamped to the top. Every edit the
      // user made below the fold therefore threw them back to the first card.
      const scrolls = this._captureScroll();
      // `innerHTML` below destroys the focused element and focus drops to the
      // document, so every re-rendering control was usable exactly once per
      // trip through the tab order.
      const focus = this._a11yCaptureFocus();
      if (!this._currentEntry) this._renderDeviceList();
      else this._renderDeviceConfig();
      // Before anything below can read a layout, so the measurements they take
      // are of the page where the user actually left it.
      this._restoreScroll(scrolls);
      // Before focus is restored: the control being returned to may be one of
      // the ones whose tab stop is written here.
      this._a11yNormalizeTabStops();
      this._a11yObserveTabStops();
      this._a11yRestoreFocusSoon(focus);
      // The bar is a new node after the `innerHTML` above, so the observer
      // measuring it is pointed at one that no longer exists. Before the
      // drawer is restored, which reads the height this publishes.
      this._narrowWatch();
      // A drawer the user left open comes back. A drawer the render kept is
      // seen, so nothing opens twice.
      this._guideRestore?.();
      // `innerHTML` above dropped the status region; put the same node back so
      // it keeps announcing rather than starting over empty each render.
      this._a11yLiveRegion();
      if (pagesScroll) {
        requestAnimationFrame(() => {
          const list = this.shadowRoot?.querySelector(".pages-list");
          if (list) list.scrollLeft = pagesScroll;
        });
      }
      // The single place the address bar is written. Every selection the URL
      // describes ends in a render, so one call here covers all of them
      // without a call threaded through each and one of them forgotten.
      //
      // Costs a string build and a compare on an unchanged path, the common
      // case. Last, so a render that threw has not already claimed a
      // selection the user cannot see.
      this._syncRoute();
    } catch (e) {
      console.error("[lizaIP] _render failed:", e);
    }
  }

  /** Every scroller above this panel that is not at the top. Ancestors only:
   *  the shadow tree is about to be replaced, so its own scrollers are new
   *  nodes a moment later and have nothing to restore. */
  _captureScroll() {
    const seen = [];
    let node = this;
    while (node) {
      if (node.scrollTop > 0) seen.push([node, node.scrollTop]);
      node = node.parentElement || node.parentNode?.host || null;
    }
    return seen;
  }

  /** Put them back, now and again next frame: a card that fills its shadow
   *  root a tick later changes the height we were clamped against. A scroller
   *  the user has since moved further down is left alone. */
  _restoreScroll(entries) {
    if (!entries?.length) return;
    const apply = () => {
      for (const [node, top] of entries) {
        if (node.isConnected && node.scrollTop < top) node.scrollTop = top;
      }
    };
    apply();
    if (typeof requestAnimationFrame === "function") requestAnimationFrame(apply);
  }

  /**
   * The `<style>` tag a render has to carry, if any.
   *
   * Empty once the stylesheet has been adopted by the shadow root, which is
   * the normal case: the root keeps it across every `innerHTML` rewrite, so
   * repeating it in the markup would only make the browser parse the same
   * hundred kilobytes again on every render.
   */
  _styleTag() {
    return this._stylesAdopted ? "" : `<style>${STYLES}</style>`;
  }

  _renderDeviceList() {
    // The setup steps, under the setup page's heading, are for an
    // administrator with no remote yet; anybody else waits to be given one.
    const setup = !this._devices.length && this._isAdmin();
    // The person entities, read once for every row's assignee chip and only
    // when one of them has assignees to name.
    let people = null;
    const personsByUser = () => (people ||= this._personsByUser?.() || null);
    this._writeView(`
      ${this._styleTag()}
      <div class="toolbar"><ha-menu-button></ha-menu-button><h1 class="main-title">lizaIP</h1></div>
      <div class="view"><ha-card outlined><div class="card-content">
        <div class="device-list">
          ${this._htmlDiscoverySlot?.() || ""}
          <section class="list-section">
            <h2 class="list-section-title"${setup ? " data-setup" : ""} tabindex="-1">${this._esc(this._t(setup ? "setup_steps_heading" : "devices_heading"))}</h2>
            ${!this._devices.length ? this._htmlNoDevices() : this._devices.map(d => {
              // Same reasoning as the config toolbar: the id is spelled out by
              // a screen reader and read by nobody, so the meta line carries
              // only the firmware version.
              const version = d.sw_version ? `<span>${this._esc(`v${d.sw_version}`)}</span>` : '';
              const assigned = this._htmlAssignedChip(
                d, this._isAdmin() && d?.assigned_users?.length ? personsByUser() : null);
              const displayTitle = (d?.title || '').trim() || d.device_id || d.entry_id || 'lizaIP';
              return `
            <div class="device-item" data-entry="${d.entry_id}" role="button" tabindex="0">
              <div class="device-icon-wrap"><ha-icon icon="mdi:remote" style="color:#fff;--mdc-icon-size:20px" aria-hidden="true"></ha-icon></div>
              <div class="device-info">
                <div class="device-title">${this._esc(displayTitle)}</div>
                ${!version && !assigned ? '' : `<div class="device-meta">${version}${assigned}</div>`}
              </div>
              ${this._htmlStatusPill(this._deviceStatus(d), d.entry_id)}
              ${this._htmlDiagnosticsMenuButton(d.entry_id, "device-item-menu")}
            </div>`;
            }).join("")}
          </section>
        </div>
      </div></ha-card></div>
      ${this._htmlDiagnosticsPill?.() || ""}
      <div class="toast" role="status" aria-live="polite"></div>`);
    const mb = this.shadowRoot.querySelector("ha-menu-button");
    if (mb) { mb.hass = this._hass; mb.narrow = this._narrow; }
    this.shadowRoot.querySelectorAll(".device-item").forEach(el =>
      el.addEventListener("click", () => this._openDevice(el.dataset.entry)));
    this._wireDiagnosticsMenus?.();
    this._wireDiscovery?.();
    this._wireUserBadges?.();
  }

  /**
   * The control at the head of a remote's toolbar.
   *
   * A Back arrow whenever there is a list worth going to -- more than one
   * remote, or one found on the network and waiting in it. A single remote
   * with nothing waiting has no list behind it, so the sidebar's own menu
   * button takes the place instead.
   *
   * Home Assistant's own back control rather than an arrow of our own: it
   * carries HA's icon, its "Back" label, and the flip to a right-pointing
   * arrow in right-to-left languages.
   */
  _htmlToolbarLead() {
    return (this._devices.length > 1 || this._discovered?.().length)
      ? `<ha-icon-button-arrow-prev id="btn-back" label="${this._esc(this._t("back"))}"></ha-icon-button-arrow-prev>`
      : `<ha-menu-button></ha-menu-button>`;
  }

  _wireToolbarLead() {
    const mb = this.shadowRoot.querySelector("ha-menu-button");
    if (mb) { mb.hass = this._hass; mb.narrow = this._narrow; }
    const bb = this.shadowRoot.querySelector("#btn-back");
    if (bb) {
      // `ha-icon-button-arrow-prev` reads the language off `hass` to decide
      // which way its arrow points; without it the arrow stays left-pointing.
      bb.hass = this._hass;
      bb.addEventListener("click", () => this._goBack());
    }
  }

  /**
   * Swap that control when a remote is found or taken away.
   *
   * Patched rather than rendered: this lands while the user is inside a
   * remote, and redrawing the view would cost them whatever they were part
   * way through.
   */
  _syncToolbarLead() {
    const slot = this.shadowRoot?.querySelector(".toolbar-lead");
    if (!slot) return;
    const html = this._htmlToolbarLead();
    if (slot.innerHTML === html) return;
    slot.innerHTML = html;
    this._wireToolbarLead();
  }

  /**
   * The list with nothing in it: the first three steps of the setup page
   * (wake up, connect, provision), with its icons. Nothing here
   * for the user to press; a remote joining the network announces itself and
   * Home Assistant hands it to the panel.
   */
  _htmlNoDevices() {
    // An administrator is waiting for a remote to join the network, so the
    // steps help. Anybody else is waiting to be given one, and they would be
    // sent setting up hardware they cannot add.
    if (!this._isAdmin()) {
      return `
      <div class="no-devices">
        <ha-icon icon="mdi:remote" aria-hidden="true"></ha-icon>
        <p>${this._esc(this._t("no_assigned_remotes"))}</p>
      </div>`;
    }
    const step = (key) => `
        <li class="setup-step">
          <svg class="setup-step-icon" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="${SETUP_STEP_ICONS[key]}"/></svg>
          <div>
            <h3 class="setup-step-title">${this._esc(this._t(`setup_${key}_title`))}</h3>
            <p>${this._t(`setup_${key}_text`)}</p>
          </div>
        </li>`;
    return `
      <ol class="no-devices">${step("wake")}${step("connect")}${step("provision")}
      </ol>`;
  }

  /**
   * What the toolbar pill says, as one answer both the markup and the live
   * region read from. Three states, not two: a missing record means we never
   * heard back, which is not the same claim as the device being offline.
   */
  _deviceStatus(device) {
    const state = !device ? "unknown" : device.available ? "online" : "offline";
    const key = { online: "device_online", offline: "device_offline", unknown: "device_unknown" }[state];
    return { state, label: this._t(key), battery: this._deviceBattery(device) };
  }

  /**
   * The remote's charge as a whole number, or null when there is nothing to
   * show. Read from `hass` rather than from the device list: the list is
   * fetched once, states arrive continuously.
   *
   * Anything that is not a number between 0 and 100 -- `unknown`, `unavailable`,
   * a sensor that has not reported yet -- is nothing to show rather than zero,
   * which would draw an empty battery and claim the remote is about to die.
   */
  _deviceBattery(device) {
    const id = device?.battery_entity;
    if (!id) return null;
    const raw = this._hass?.states?.[id]?.state;
    // `Number("")` is 0, and an empty state is no reading at all.
    if (raw === undefined || raw === null || String(raw).trim() === "") return null;
    const level = Number(raw);
    if (!Number.isFinite(level)) return null;
    return Math.max(0, Math.min(100, Math.round(level)));
  }

  /**
   * The pill's markup, shared by the toolbar and the device list.
   *
   * The percentage is text, not just fill width: a gauge whose only reading is
   * how far the green reaches conveys information by shape alone (1.4.1), and
   * says nothing at all to a screen reader. `--liza-battery` is what the fill
   * is drawn from, so the level can later be updated without re-rendering.
   * `entryId` ties a list pill to its device; the toolbar's follows the open one.
   */
  _htmlStatusPill(status, entryId) {
    const hasBattery = status.battery !== null && status.battery !== undefined;
    const charge = hasBattery ? `${status.battery}%` : "";
    const entry = entryId ? ` data-entry="${this._esc(entryId)}"` : "";
    return `
        <span class="toolbar-status ${status.state}${hasBattery ? ' has-battery' : ''}"${entry}${hasBattery ? ` style="--liza-battery:${status.battery}%"` : ''}>
          <span class="toolbar-status-fill" aria-hidden="true"></span>
          <span class="toolbar-status-dot ${status.state}" aria-hidden="true"></span>
          <span class="toolbar-status-text">${this._esc(status.label)}${hasBattery ? ` <span class="toolbar-status-charge">${charge}</span>` : ''}</span>
        </span>`;
  }

  /**
   * Follow the battery between renders.
   *
   * `set hass` deliberately does not re-render, so the pill would otherwise
   * hold the charge it was painted with. Patching the two things that change
   * -- the fill width and the number beside the word -- costs one query per
   * state change and leaves the rest of the view alone.
   */
  _refreshBatteryPill() {
    const pills = this.shadowRoot?.querySelectorAll(".toolbar-status") || [];
    for (const pill of pills) this._refreshPillCharge(pill);
  }

  _refreshPillCharge(pill) {
    const entry = pill.dataset?.entry || this._currentEntry;
    const level = this._deviceBattery(this._devices?.find(d => d.entry_id === entry));
    const charge = pill.querySelector(".toolbar-status-charge");
    if (level === null) {
      pill.classList.remove("has-battery");
      pill.style.removeProperty("--liza-battery");
      if (charge) charge.remove();
      return;
    }
    pill.classList.add("has-battery");
    pill.style.setProperty("--liza-battery", `${level}%`);
    if (charge) { charge.textContent = `${level}%`; return; }
    const text = pill.querySelector(".toolbar-status-text");
    if (!text) return;
    const span = document.createElement("span");
    span.className = "toolbar-status-charge";
    span.textContent = `${level}%`;
    text.append(" ", span);
  }

  /**
   * WCAG 4.1.3 Status Messages: a device dropping offline never gets focus, so
   * it has to reach a live region. Not `role="status"` on the pill, because
   * `_renderDeviceConfig` replaces the shadow root on every tick -- a recreated
   * region reports nothing, and a surviving one would repeat itself forever.
   * Hence the comparison against the last state; the first paint is silent.
   */
  _announceDeviceStatus(status, name) {
    // Keyed by device: opening an offline device after an online one is not
    // a device going offline, and announcing it would report a non-event.
    const previous = this._lastAnnouncedStatus;
    this._lastAnnouncedStatus = { entry: this._currentEntry, state: status.state };
    if (!previous || previous.entry !== this._currentEntry) return;
    if (previous.state === status.state) return;
    this._a11yAnnounce?.(this._t("device_status_announced", { name, state: status.label }));
  }

  _renderDeviceConfig() {
    const bp = this._blueprint;
    if (!bp) return;
    // The markup below replaces whatever view is up, the settings demos
    // included, and a timer left running would draw into the detached one.
    this._stopSettingsDemos?.();
    const device = this._devices.find(d => d.entry_id === this._currentEntry);
    const status = this._deviceStatus(device);
    const title = (device?.title || '').trim() || device?.device_id || this._currentEntry || 'lizaIP';
    // The device id is deliberately not shown: 32 hex characters spelled out
    // one by one bury the name beside them (2.4.6). It stays the fallback
    // where there is no title, because then it is the only name there is.
    const titleInner = `<span class="title-text">${this._esc(title)}</span>`;

    this._writeView(`
      ${this._styleTag()}
      <div class="toolbar">
        <span class="toolbar-lead">${this._htmlToolbarLead()}</span>
        ${this._htmlStatusPill(status)}
        <h1 class="main-title">${titleInner}</h1>
        ${this._develPanel() ? '<span class="toolbar-devel"></span>' : ""}
        <!-- No aria-label: it read "Buttons / Actions", which is just the two
             tabs' own names concatenated, so a reader heard "Buttons" twice
             before reaching anything. A tablist's name is optional and there is
             only one on the page, so there is nothing to disambiguate. -->
        <!-- HA's tab group, which supplies the tablist and tab roles and the
             arrow keys; the tabs carry HA's icons, not emoji. -->
        <ha-tab-group class="toolbar-tabs" active="${this._activeTab}">
          <ha-tab-group-tab slot="nav" panel="buttons" class="toolbar-tab" data-tab="buttons"
                            id="liza-tab-buttons"${this._activeTab === TAB.PAGES ? ' active' : ''}><ha-icon icon="mdi:view-grid-outline" aria-hidden="true"></ha-icon>${this._t("tab_pages")}</ha-tab-group-tab>
          ${!this._develPanel() ? "" : `
          <ha-tab-group-tab slot="nav" panel="devel" class="toolbar-tab" data-tab="devel"
                            id="liza-tab-devel"${this._activeTab === TAB.DEVEL ? ' active' : ''}><ha-icon icon="mdi:stethoscope" aria-hidden="true"></ha-icon>${this._t("tab_devel")}</ha-tab-group-tab>`}
          <!-- Last and icon-only: settings are visited rarely, and a gear at
               the far end is where they are looked for. The name a reader
               hears comes from aria-label; title shows it on hover.
               NB: no backticks in this comment; it sits in a template. -->
          <ha-tab-group-tab slot="nav" panel="settings" class="toolbar-tab toolbar-tab-icon" data-tab="settings"
                            id="liza-tab-settings"${this._activeTab === TAB.SETTINGS ? ' active' : ''}
                            aria-label="${this._esc(this._t("tab_settings"))}" title="${this._esc(this._t("tab_settings"))}"><ha-icon icon="mdi:cog" aria-hidden="true"></ha-icon></ha-tab-group-tab>
        </ha-tab-group>
        <!-- Outside the tablist: neither is a tab, and a reader walking the
             tabs with the arrow keys must not land on them. -->
        ${this._htmlGuideButton?.("toolbar-guide") || ""}
        ${this._htmlDiagnosticsMenuButton(this._currentEntry, "toolbar-menu")}
      </div>
      <!-- tabindex="-1", not "0": a tabpanel earns a tab stop only when it has
           no focusable content, and this one wraps the entire view. -->
      <div class="view" id="liza-tabpanel" role="tabpanel" aria-labelledby="liza-tab-${this._activeTab}" tabindex="-1">
        ${this._activeTab === TAB.PAGES ? this._htmlButtonsView(bp)
          : this._activeTab === TAB.DEVEL ? this._htmlDevelView()
          : this._htmlSettingsView()}
      </div>
      ${this._htmlDiagnosticsPill?.() || ""}
      <div class="toast" role="status" aria-live="polite"></div>`);

    this._wireToolbarLead();
    // After the markup, because announcing re-attaches the live region to a
    // shadow root the assignment above has just emptied.
    this._announceDeviceStatus(status, title);
    // The group's own event covers the arrow keys, which move the selection
    // without a click; the click covers a press on the tab already shown.
    this.shadowRoot.querySelector(".toolbar-tabs")?.addEventListener("wa-tab-show", (ev) => {
      if (ev.detail?.name && ev.detail.name !== this._activeTab) this._switchTab(ev.detail.name);
    });
    this.shadowRoot.querySelectorAll(".toolbar-tab").forEach(el =>
      el.addEventListener("click", () => this._switchTab(el.dataset.tab)));

    if (this._activeTab === TAB.PAGES) this._wireButtonsView(bp);
    else if (this._activeTab === TAB.DEVEL) this._mountDevelHost();
    else this._wireSettingsView();
    // After the tabs' own wiring: the toolbar menu and the pill sit outside
    // every view, and a view that threw would otherwise take them with it.
    this._wireDiagnosticsMenus?.();
    this._wireGuideButton?.();
    this._mountDevelBadge();
  }

}

// Apply mixins. I18n goes first: every other mixin calls `_t`.
applyMixins(
  LizaRemotePanel.prototype,
  I18nMixin,
  DataMixin,
  HelpersMixin,
  EditorMixin,
  VariablesMixin,
  StatesMixin,
  MenuMixin,
  PagesMixin,
  AddPageMixin,
  SubentryFlowMixin,
  ButtonsViewMixin,
  SettingsViewMixin,
  DiagnosticsMixin,
  RestoreViewMixin,
  ThemeDownloadMixin,
  GuideViewMixin,
  DiscoveryMixin,
  PeopleViewMixin,
  A11yMixin,
  RouteMixin,
);

// The name `panel.py` registers with Home Assistant's frontend: the two move
// together. A browser tab still open from before a rename holds the old tag
// and needs a reload.
if (!customElements.get("lizaip-panel")) {
  customElements.define("lizaip-panel", LizaRemotePanel);
}

// Exported so the panel tests can exercise a prototype method directly: the
// element itself cannot be constructed outside a browser.
export { LizaRemotePanel };

