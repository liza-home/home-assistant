/**
 * lizaIP Panel — action editor and button-assignment lifecycle.
 *
 * Mounts and proxies Home Assistant's `ha-automation-action` editor, commits
 * click/long-touch/cycle sequences into button assignments, and handles button
 * unassignment and slot moves.
 *
 * Assigned onto the panel's prototype like every other mixin, so these methods
 * run with `this` bound to the panel element.
 */

import { irBlobOf, isMovableSlot } from "./lizaip-helpers.js";
import { isGridBtn, isConfigured } from "./lizaip-buttons-view.js";

export const EditorMixin = {
  _onSequenceChanged(ev) {
    ev.stopPropagation();
    const value = ev.detail?.value;
    if (!Array.isArray(value)) return;
    const key = this._selectedButton?.key;
    // Deleting the last action is clearing the button, so it goes through the
    // same method as ✕ and the Delete key. Guarded on the list having held
    // something: an empty list at an empty button is a report, not a deletion.
    if (value.length === 0 && this._sequence?.length) {
      this._unassignButton();
      return;
    }
    const cycling = this._cycleEnabled(key);
    // Cycling, every action in the list is a press and the list is kept whole.
    // Otherwise the cap still holds: the editor shows one action because the
    // button runs one action.
    this._sequence = cycling
      ? value.slice()
      : (value.length > 0 ? [value[0]] : []);
    if (this._editorEl && this._editorEl.actions !== this._sequence) {
      this._editorEl.actions = this._sequence;
    }
    if (this._editorEl) this._enforceSingleAction(this._editorEl);
    // What the presses looked like *before* this event, taken now because the
    // commit below is about to overwrite part of it: `_syncToggleFirstStep`
    // rewrites `rules[0].config` to the new press 1 while leaving its icon and
    // tooltip alone, so by the time `_applyCycle` ran, slot 0 was the incoming
    // action wearing the outgoing appearance -- and matching against that
    // handed press 1's old icon to whichever press had just been dragged into
    // its place. Deep-copied so the commit cannot reach into it afterwards.
    const prevRules = cycling
      ? (this._toggleRules(key) || []).map(r => JSON.parse(JSON.stringify(r)))
      : null;
    // Press 1's face, before anything touches it. Taken ahead of the commit
    // because the commit is one of the things that may rewrite it.
    const faceBefore = cycling ? this._pressOneFace(key) : "";
    // Order matters. `_commitCurrentToAssignment` resolves press 1 into
    // `config` and `action_id`; `_applyCycle` then copies that into `rules[0]`
    // and writes the rest, so it has to run second or step 1 would be built
    // from an assignment that has not been updated yet.
    this._commitCurrentToAssignment();
    if (cycling) this._applyCycle(key, prevRules);
    // A blank grid button could not become the context when it was clicked,
    // so the first action it gets has to make it one -- otherwise the face and
    // the slider ignore it until the button is selected again.
    if (isGridBtn(key) && this._contextKey !== key && this._mayBeContext(key)) {
      this._contextKey = key;
    }
    this._scheduleAutoSave();
    this._refreshSVG();

    // The card's Button icons and Slider sections are derived from the button's
    // *entity*, which is picked inside this editor — so adding an action to an
    // empty button left them missing until the button was reselected.
    //
    // Gated on the *resolved target entity* rather than fired on every event.
    // This handler runs on each keystroke inside the editor, and if the entity
    // has not changed then nothing entity-derived can have: rebuilding would be
    // wasted work and would move focus around inside the rebuilt subtree for no
    // reason. The corollary matters as much as the obvious case — repointing an
    // already-configured button at a *different* entity must refresh too, not
    // just going from none to one — so this compares values instead of testing
    // for emptiness. Losing the entity (-> "") is a change like any other, and
    // the sections disappear.
    //
    // The press rows refresh for a second reason: each row is titled by what
    // its press does, and a press with no row is a press whose icon and
    // tooltip cannot be reached.
    //
    // Compared by *content*, not by length. Dragging a press to a new position
    // leaves the count alone and renames every row it passed, so a length test
    // left the titles describing the order the list used to be in.
    const entity = this._entityOfSelectedButton();
    const sig = this._cycleSignature();
    // Press 1's face moving is the one change the partial refresh cannot
    // carry. Its Image is inside the refreshed host, but its Tooltip is
    // deliberately a sibling of that host -- so that an entity change cannot
    // throw away a name typed and not yet confirmed -- and nothing else
    // rewrites it. Reorder press 1 away and the row updated its heading, its
    // glyph and every other press, while the Tooltip underneath went on
    // showing the wording of the press that used to lead: a row contradicting
    // itself, and the stale text committed back the next time the field was
    // left.
    //
    // Re-rendered whole instead. The reason the card patches rather than
    // renders is the action editor, which must not be rebuilt under someone
    // typing in it -- but a face only moves when a press is dropped, added or
    // deleted, and none of those happen mid-keystroke. The partial path still
    // handles every other case, which is all of the frequent ones.
    if (cycling && this._pressOneFace(key) !== faceBefore) {
      this._lastSectionsEntity = entity;
      this._lastCycleSig = sig;
      this._render();
    } else if (entity !== this._lastSectionsEntity || (cycling && sig !== this._lastCycleSig)) {
      this._lastSectionsEntity = entity;
      this._lastCycleSig = sig;
      this._refreshButtonEntitySections();
    }
  },

  /**
   * Press 1's stored appearance, as one comparable string.
   *
   * Image and tooltip together, because they move together: a press carries
   * both or neither. Null-separated so a value ending where the next begins
   * cannot read as a different pair.
   */
  _pressOneFace(key) {
    const a = this._editAssign?.(key);
    return `${a?.icon || ""}\u0000${a?.tooltip || ""}`;
  },

  /**
   * The entity target a button addresses, for lending to a press without one.
   *
   * Entity-keyed only: an area or device target cannot be checked against a
   * step's domain, so those are left alone rather than guessed at.
   */
  _assignTarget(config) {
    const target = this._firstStep(config).target;
    const entity = Array.isArray(target?.entity_id) ? target.entity_id[0] : target?.entity_id;
    return typeof entity === "string" && entity.includes(".") ? target : null;
  },

  /**
   * *step* with the button's target filled in, when it has none of its own.
   *
   * Guarded on domain, so a `script.turn_on` or `notify.*` step inside a cycle
   * is never handed a media player. A step that selects its entity through
   * `data.entity_id` is left alone: `resolve_target_entities` reads `target`
   * first, so lending one would silently retarget the step.
   */
  _stepWithTarget(step, target) {
    if (!target || !step || typeof step !== "object") return step;
    if (step.target && Object.keys(step.target).length) return step;
    if (step.data?.entity_id) return step;
    const entity = Array.isArray(target.entity_id) ? target.entity_id[0] : target.entity_id;
    const service = typeof step.action === "string" ? step.action : step.service;
    if (String(service || "").split(".")[0] !== String(entity).split(".")[0]) return step;
    return { ...step, target: JSON.parse(JSON.stringify(target)) };
  },

  /**
   * What the press rows are drawn from, as one comparable string.
   *
   * Only the things a row shows: the service each press calls, in order. An
   * edit *inside* a press -- retargeting it, changing its data -- does not
   * rename its row, so including those would rebuild the rows on keystrokes
   * that change nothing about them.
   */
  _cycleSignature() {
    return (this._sequence || [])
      .map(step => this._stepService([step]) || "?")
      .join("|");
  },

  /**
   * Write the editor's action list back out as the button's presses.
   *
   * `rules[0]` is press 1 and must stay equal to `config`, which
   * `_commitCurrentToAssignment` has just resolved -- so it is copied from the
   * assignment rather than rebuilt from the list, and carries the same
   * `action_id`. Presses 2..N come from the rest of the list.
   *
   * Icons and tooltips travel with the *action*, not with the slot.
   *
   * They used to be carried across by index, on the argument that press 2
   * should keep looking like press 2. That held while the only way to change
   * the list was to retype it. Once the list could be dragged -- and once the
   * summary drew each press's glyph and its name side by side -- it stopped
   * holding: dragging Pause above Play left the pause glyph sitting on Play,
   * and the chip read "1. Playing" under a pause icon. The icon is a picture
   * *of the action*; an action that moves has to take its picture with it.
   *
   * Matched on the press's config, so a reorder is an exact match and every
   * press keeps what the user gave it. Press 1 included: its face is stored on
   * the assignment rather than on its rule, so it is lent to the matcher going
   * in and written back coming out. A press whose config has *changed*
   * matches nothing, and falls back to whatever was in its slot: that is the
   * user retargeting the step they are working on, and their tooltip should
   * survive them changing their mind about which light it points at. Slots
   * already claimed by a match are not offered again, so an inserted press
   * cannot inherit the appearance of one that is still on screen.
   *
   * Below two presses there is no cycle -- that is just the button's own
   * action, which `config` already holds. The block is deleted rather than
   * left at one rule, because `sanitize_toggle` reads presence as "this button
   * toggles" and a one-rule block would claim that while doing nothing.
   */
  _applyCycle(key, prevRules = null) {
    const target = this._editAssignEnsure(key);
    if (!target) return;
    if (this._sequence.length < 2) { delete target.toggle; return; }
    // The caller's snapshot when there is one -- see `_onSequenceChanged`, the
    // live block has had `rules[0].config` rewritten by then. Falling back to
    // the live block keeps the method usable on its own.
    const prevRaw = Array.isArray(prevRules)
      ? prevRules
      : (Array.isArray(target.toggle?.rules) ? target.toggle.rules : []);
    // Press 1 wears the assignment's own `icon`, `state_icons` and `tooltip`,
    // so slot 0 looks faceless to the matcher and a drag moved only half the
    // face. Lending it the assignment's lets it move like any other press.
    //
    // Seeded onto a copy -- the caller's snapshot is not ours to edit.
    const prev = prevRaw.map((r, i) => (i === 0
      ? {
        ...r,
        icon: r.icon || target.icon || "",
        tooltip: r.tooltip || target.tooltip || "",
        state_icons: r.state_icons || target.state_icons,
      }
      : r));
    // A press added from the action library is a shared entry, so it arrives
    // with `data` but no target of its own. Press 1 takes the assignment's
    // config and always has one; lending it to the rest keeps them alike.
    const own = this._assignTarget(target.config);
    const rules = this._sequence.map((step, i) => {
      if (i === 0) {
        return { config: JSON.parse(JSON.stringify(target.config || [step])) };
      }
      const lent = this._stepWithTarget(JSON.parse(JSON.stringify(step)), own);
      // The lent target belongs to the step itself too: press 1 is rebuilt
      // from `_sequence` by `_commitCurrentToAssignment`, so a press dragged
      // to the front would otherwise arrive back without its target.
      if (lent.target && !step.target) {
        step.target = JSON.parse(JSON.stringify(lent.target));
      }
      return { config: [lent] };
    });

    // Exact matches first, every one of them, before any slot is handed out on
    // position. One pass would let an inserted press claim slot 0 on position
    // and leave the press that actually belongs there to inherit its
    // neighbour's icon -- the whole row shifted by one, which is the failure
    // this change exists to prevent.
    const taken = new Set();
    const from = new Array(rules.length).fill(null);
    rules.forEach((rule, i) => {
      const want = JSON.stringify(rule.config);
      const at = prev.findIndex((r, j) => !taken.has(j) && JSON.stringify(r.config) === want);
      if (at !== -1) { taken.add(at); from[i] = prev[at]; }
    });
    rules.forEach((_, i) => {
      if (from[i] || taken.has(i) || !prev[i]) return;
      taken.add(i);
      from[i] = prev[i];
    });

    // A press with no source after both passes is a genuinely new one: no
    // step matched it and no slot was free to inherit from. Open its row, so
    // a step the user has just added is a step whose Image and Tooltip are in
    // front of them rather than one heading down a collapsed list.
    //
    // Retargeting a press in place does not count -- it still takes `prev[i]`
    // on the positional pass -- so editing an existing step never springs its
    // row open under the user.
    from.forEach((was, i) => {
      if (i > 0 && !was) this._openPresses?.add(`${key}:${i}`);
    });

    rules.forEach((rule, i) => {
      const was = from[i];
      if (was?.icon) rule.icon = was.icon;
      if (was?.state_icons) rule.state_icons = was.state_icons;
      if (was?.tooltip) rule.tooltip = was.tooltip;
      // Resolve-or-create, exactly as press 1 does. `action_id` is what the
      // Actions view counts uses by, so a press without one is a press the
      // library thinks nobody is using -- which is how an action still on a
      // button gets reported as safe to delete. Skipped for a press that calls
      // no service -- a delay, a condition -- which has no entry to be.
      const id = i === 0
        ? target.action_id
        : (this._stepService(rule.config) ? this._resolveAction(rule.config).id : "");
      if (id) rule.action_id = id; else delete rule.action_id;
    });

    // ...and back out again. Press 1's face is stored on the assignment, so the
    // one it just won has to be written there; left on `rules[0].icon` it would
    // be invisible and the row would go on showing the press that used to lead.
    //
    // Only when there was a cycle to reorder. A button with one action and an
    // image gains its first cycle with `prev` empty and slot 0 never in play,
    // and clearing on that path would wipe the image off every button the
    // moment it got a second action. Once there is a cycle, slot 0 takes part
    // like any other: a press inserted at the front matched nothing and starts
    // blank, exactly as a press inserted anywhere else does.
    if (prev.length) {
      const lead = rules[0];
      if (lead.icon) target.icon = lead.icon; else delete target.icon;
      if (lead.state_icons) target.state_icons = lead.state_icons;
      else delete target.state_icons;
      // A name that travelled in with a press is one the user typed, and the
      // flag is what stops the generated name overwriting it on next render.
      if (lead.tooltip) { target.tooltip = lead.tooltip; target.tooltip_edited = true; }
      else { delete target.tooltip; delete target.tooltip_edited; }
      delete lead.icon;
      delete lead.state_icons;
      delete lead.tooltip;
    }
    target.toggle = { mode: "cycle", rules };
  },

  // The entity the selected button currently resolves to, or "" for none.
  // Normalised to a string so the change test never compares null to undefined
  // and reports a change that did not happen.
  _entityOfSelectedButton() {
    const btn = this._selectedButton;
    if (!btn) return "";
    const assign = this._editAssign(btn.key);
    if (!assign?.config) return "";
    return this._getTargetEntityFromConfig(assign.config) || "";
  },

  _commitCurrentToAssignment() {
    const btn = this._selectedButton;
    if (!btn) return;
    const existing = this._editAssign(btn.key) || {};
    // The label input is pre-filled with the *auto* label, so its value is only
    // meaningful once the user has actually typed in it (_tooltipEdited).
    const nameInput = this.shadowRoot?.querySelector(".config-tooltip-input");
    const customName = existing._tooltipEdited ? (nameInput?.value?.trim() || "") : "";
    // Emptying the field names nothing, so it hands the button back to the
    // derived label instead of claiming a blank one — the same release ↺ does.
    const tooltipCleared = !!existing._tooltipEdited && !customName;
    if (tooltipCleared) delete existing.tooltip_edited;
    // A label typed in an earlier session is just as much the user's as one
    // typed a moment ago, but `_tooltipEdited` does not survive a reload —
    // `tooltip_edited` is the stored half of the same fact. Without it, picking a
    // new action for the button below re-derived `label` and silently threw a
    // label the user typed last week away.
    const typedName = customName || (existing.tooltip_edited ? existing.tooltip : "");

    if (!this._sequence.length) {
      // No action in editor — only update label if needed
      if (customName || tooltipCleared) {
        existing.tooltip = customName;
        if (customName) existing.tooltip_edited = true;
        this._editAssignEnsure(btn.key);
        const target = this._editAssign(btn.key);
        Object.assign(target, existing);
        // `Object.assign` copies keys, it cannot remove one — the release above
        // only reaches the stored record if we delete it there as well.
        if (tooltipCleared) delete target.tooltip_edited;
      }
      return;
    }

    // Resolve/create action in library. Matching on the service alone made every
    // play_media button collapse onto the first play_media entry in the library —
    // which is how a button ends up wearing another button's name and artwork.
    //
    // Press 1, not the whole cycle. While cycling, `_sequence` holds one action
    // per press and only the first of them is what the *button* is.
    const seq = this._clickSequence();
    const service = this._stepService(seq);
    const action = this._resolveAction(seq);

    const entity = this._getTargetEntityFromConfig(seq);
    const prevPayload = this._getPayloadDisplay(existing.config);
    const nextPayload = this._getPayloadDisplay(seq);

    const prevConfig = existing.config;
    if (irBlobOf(prevConfig) !== irBlobOf(seq)) delete existing.ir_key;
    existing.action_id = action.id;
    existing.config = seq;
    this._applyAutoSliderSubject?.(btn.key, existing, prevConfig);

    // Remember what the command's target was called, while it still resolves.
    // The dropdown stores a page id, so once that page is deleted the button
    // could only ever report "Page 3" — a number the user never chose and
    // cannot act on. Written only when the target resolves: a save made while
    // the target is already broken must not overwrite a good remembered name
    // with the id-derived stand-in. A button that stops being an internal
    // command clears it, so a stale hint cannot outlive what it described.
    if (!this._internalCommandProblem(seq, service)) {
      const targetName = this._internalCommandTargetName(seq, service);
      if (targetName) existing.internal_target_name = targetName;
      else delete existing.internal_target_name;
    }

    // Respect an explicitly edited label; otherwise keep the auto label in sync
    // with the payload the user just picked. An empty auto label means we have
    // nothing better to say — keep whatever the template or the user already set
    // rather than blanking it.
    const autoTooltip = this._computeTooltip(action, entity, seq);
    existing.tooltip = typedName || autoTooltip || existing.tooltip || "";
    if (customName) existing.tooltip_edited = true;

    // An image inherited from a template (or from a previously selected media item)
    // must not survive a payload change — only a user-pinned one does.
    if (!existing.icon_pinned && existing.icon && prevPayload?.thumbnail !== nextPayload?.thumbnail) {
      delete existing.icon;
    }

    // Written back through the slot so a commit under a context lands in the
    // override table rather than overwriting the page default with it.
    this._editAssignEnsure(btn.key);
    Object.assign(this._editAssign(btn.key), existing);
    // The card renders `rules[0]` through this editor, and the executor runs
    // `rules[position]` — so an action edited here has to reach step 1 too, or
    // the first press would run something the user can no longer see.
    this._syncToggleFirstStep?.(this._editAssign(btn.key));
  },

  /**
   * The library entry for this sequence, created if the library has none.
   *
   * Factored out of `_commitCurrentToAssignment` so a cycle's later presses are
   * linked exactly the way its first one is. `action_id` is what the Actions
   * view counts uses by, so a press resolved any other way -- or not at all --
   * is a press the library believes nobody is using, which is how an action
   * still on a button gets reported as safe to delete.
   *
   * Returns an entry for any sequence, including one whose first step calls no
   * service at all -- a delay, a condition. That is deliberately the behaviour
   * `_commitCurrentToAssignment` has always had for a button's own action, and
   * changing it here would change what a plain button stores. Callers that must
   * not mint a serviceless entry (a cycle's later presses) check
   * `_stepService` first.
   */
  _resolveAction(sequence) {
    const service = this._stepService(sequence);
    const found = this._findMatchingAction(sequence);
    if (found) return found;
    const id = crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36);
    const action = { id, name: this._deriveActionName(service), service, states: [] };
    if (this._isPayloadService(service)) {
      action.payload_identity = this._payloadIdentity(sequence[0]?.data);
    }
    this._actions.push(action);
    return action;
  },

  /**
   * Find the library entry that describes this exact sequence.
   *
   * For a service that carries its identity in the payload (play_media,
   * select_source, …) the service name alone is not enough — matching on it
   * would hand back a different button's entry, along with its name and icon.
   */
  _findMatchingAction(sequence) {
    if (!sequence.length) return null;
    const step = sequence[0];
    const svc = this._stepService(sequence);
    if (!svc) return null;
    const candidates = this._actions.filter(a => a.service === svc);
    if (!candidates.length) return null;
    if (!this._isPayloadService(svc)) return candidates[0];

    // An empty identity is itself an identity: it means "the generic entry for
    // this service". Returning null here instead would mint a brand-new library
    // entry on every autosave, so a half-configured button quietly filled the
    // library with duplicates. `??` (not `||`) so a stored empty identity is
    // honoured rather than being recomputed from the entry's own config.
    const identity = this._payloadIdentity(step.data);
    return candidates.find(a => (a.payload_identity ?? this._payloadIdentity(a.config?.[0]?.data)) === identity) || null;
  },

  _unassignButton() {
    const btn = this._selectedButton;
    if (!btn) return;

    // Under a context, ✕ means "back to inherited", and deletion is how that is
    // spelled — there is no "Inherited" entry in any dropdown for the same
    // reason. The whole entry goes, not just its action fields: an override is
    // a whole sub-assignment, so a half-cleared one would be an override that
    // says "do nothing" rather than one that says nothing, and those are
    // different behaviours. It also keeps `hasOverride` a presence test.
    if (this._editingOverride(btn.key)) {
      this._editAssignDelete(btn.key);
      this._sequence = [];
      this._scheduleAutoSave();
      this._editorEl = null;
      this._render();
      return;
    }

    const existing = this._editAssign(btn.key);
    if (existing) {
      // ✕ means "clear this button", once. It used to work down a list of
      // fields and keep a pinned image — and the icon picker pins every icon it
      // writes, so a chosen icon could not be cleared here at all: on a button
      // that had only an icon ✕ visibly did nothing, and on one that had an
      // action too it dropped the action and left the icon behind for good.
      // There is no reading of one ✕ on one card under which that is what the
      // user asked for.
      //
      // A whitelist rather than a longer delete list, because the delete list
      // is what went stale: it never learned about `interactions`,
      // `overrides`/`slider_factor` or the slider's hidden
      // -icon flag, and it would not learn about the next field either. What
      // survives is stated here, and everything else on the record goes by
      // construction.
      //
      // What survives is `overrides`, and only that. They are not this card's
      // settings: they say what the *fixed* controls do while this button is
      // the selection, they are edited from those buttons' own cards, and both
      // `_mayBeContext` and the store's `_is_empty_button` are built to keep an
      // overrides-only button for exactly this reason — clearing an action must
      // not silently destroy them. Scope is this button's record and nothing
      // else: no other button, and nothing on the page.
      //
      // The *frozen* half only. A string override names a capability or service
      // resolved against this button's own slider subject, which ✕ just took
      // away, so keeping one leaves a setting for a retarget that no longer
      // happens and the next device chosen would silently inherit it. A frozen
      // sub-assignment carries its own target and survives on its own terms.
      //
      // `slider_vertical` is excluded by name rather than by shape, and that
      // exclusion is the whole point of naming it. It is a `{entity_id,
      // control}` block, so it *is* an object and would sail through the shape
      // test -- but it is not a frozen sub-assignment, it is this button's own
      // retarget, and the subject it names is precisely what ✕ was asked to
      // take away. Keeping it would leave a cleared button still pointing the
      // page's slider at a device, which is the one outcome ✕ must not have.
      const kept = {};
      const frozen = Object.fromEntries(
        Object.entries(existing.overrides || {}).filter(
          ([k, v]) => k !== "slider_vertical" && typeof v === "object" && v,
        ),
      );
      if (Object.keys(frozen).length > 0) kept.overrides = frozen;
      // Explicit null, not absence: the backend inherits a *missing* dynamic
      // key from the stored assignment (so a panel that knows nothing about
      // bindings can't destroy them). Dropping the record is exactly that
      // absence, so a bound button cleared here would be re-filled with its
      // name and payload by the next refresh and come back on its own. The
      // null is therefore kept whatever else survives, and is reason enough on
      // its own to keep the record: `_is_empty_button` drops the entry once the
      // backend has seen the unbind.
      //
      // Presence, not truth: an already-unbound button holds `dynamic: null`,
      // and a truthiness test reads that as nothing to say. It is not — assign
      // an action to such a button and clear it again, and the record would go
      // with the unbind still inside it, letting the merge on the next save
      // inherit the binding from disk all over again.
      if (Object.hasOwn(existing, "dynamic")) kept.dynamic = null;

      // Nothing worth keeping means no record. A record holding only overrides
      // or only the unbind is not "assigned" to any reader — `isConfigured`,
      // `_mayBeContext` and `_isAssignedRecord` all call it blank — so the
      // card, the face and the page's filled count agree with the store either
      // way.
      //
      // Written through `_editContainer` rather than `this._assignments`, which
      // is what it returns on this branch, so that no writer here bypasses the
      // edit slot.
      const container = this._editContainer(btn.key);
      if (Object.keys(kept).length && container) container[btn.key] = kept;
      else this._editAssignDelete(btn.key);
    }
    this._sequence = [];
    this._scheduleAutoSave();
    // The cleared button may have been the context, and is blank now, so a
    // context pointing at it goes with it. `_liveContextKey` would ignore the
    // stale key anyway, but leaving it set keeps the grid button highlighted
    // and the card in override mode — the panel showing a selection that no
    // longer exists.
    this._revalidateContext();
    this._editorEl = null;
    this._render();
  },

  /**
   * Arm a move: the next control clicked on the face receives this button's
   * configuration.
   *
   * A move is two gestures with a state in between, so that state is held and
   * drawn rather than implied. The face marks the armed button; clicking it
   * again, pressing Escape or leaving the page calls it off.
   */
  _beginMove(key) {
    if (!key) return;
    this._disarmMove();
    this._moveSourceKey = key;
    // Escape calls it off from anywhere, which matters because the armed state
    // swallows the next click on the face: without a way out that is not a
    // click, changing your mind means completing a move you did not want.
    window.addEventListener?.("keydown", this._moveKey = (e) => {
      if (e.key === "Escape") this._cancelMove();
    });
    this._render();
  },

  // Drop the armed state without drawing. The two ways out of a move — called
  // off, or carried out — both pass through here so the listener cannot outlive
  // the state it belongs to.
  _disarmMove() {
    if (this._moveKey) {
      window.removeEventListener?.("keydown", this._moveKey);
      this._moveKey = null;
    }
    this._moveSourceKey = null;
  },

  _cancelMove() {
    if (!this._moveSourceKey) return;
    this._disarmMove();
    this._render();
  },

  /**
   * A move in one gesture: dragged from `fromKey`, released on `toKey`.
   * `_moveButtonTo` decides what it means. Arms the state without
   * `_beginMove`'s render, which would rebuild the face under the gesture.
   */
  _dropButtonOn(fromKey, toKey) {
    const hadArmed = !!this._moveSourceKey;
    this._disarmMove();
    if (!fromKey || !toKey || fromKey === toKey) {
      // Only when something was showing: with nothing armed there is nothing to
      // unpaint, and the drag cleared its own marks as it ended.
      if (hadArmed) this._render();
      return;
    }
    this._moveSourceKey = fromKey;
    this._moveButtonTo(toKey);
  },

  /**
   * Land the armed button's configuration on `targetKey`, and `targetKey`'s
   * back on it.
   *
   * A swap rather than an overwrite, because a move onto an occupied slot has
   * to do *something* with what was there and the only lossless answer is the
   * empty place the move just made. Onto an empty slot the exchange is a plain
   * move, which is the ordinary case and reads as one.
   *
   * Whole records change hands, not a chosen set of fields. A button's
   * configuration is everything on it — its action, its label, its icon, its
   * `overrides`, its slider retarget — and a move that relocated some of it
   * would leave the rest behind on a button that no longer has the action it
   * qualified.
   */
  _moveButtonTo(targetKey) {
    const sourceKey = this._moveSourceKey;
    this._disarmMove();
    if (!sourceKey || !targetKey || sourceKey === targetKey) { this._render(); return; }

    // Neither end may be a slot that holds no button record -- see
    // `isMovableSlot`. Stated here, the only place that sees both ends of a
    // move, rather than once per gesture.
    if (!isMovableSlot(sourceKey) || !isMovableSlot(targetKey)) {
      this._toast(this._t("not_a_button_slot"));
      this._render();
      return;
    }

    // Both ends must live in the same container, and the comparison says so
    // directly rather than restating the scoping rules. Under a live context an
    // overridable fixed button resolves to the override table while a grid
    // button resolves to the page map, and carrying a record across that line
    // would change what it *means* — an override is what a control does while
    // one button is selected, a page default is what it does otherwise. The
    // source is resolved without `create`, so a refused move cannot leave an
    // override table behind that the user never asked for.
    const from = this._editContainer(sourceKey);
    const source = from?.[sourceKey];
    if (!source) { this._render(); return; }
    const to = this._editContainer(targetKey, { create: true });
    if (!to || to !== from) {
      this._toast(this._t("different_scope"));
      this._render();
      return;
    }

    const target = to[targetKey];
    // Presence, not truth, exactly as `_unassignButton` reads it: `dynamic:
    // null` is a recorded unbind and a truthiness test would call it nothing.
    const hadDynamic = (rec) => !!rec && Object.hasOwn(rec, "dynamic");
    const sourceBound = hadDynamic(source);
    const targetBound = hadDynamic(target);

    // A slot that was bound and receives a record with nothing to say about
    // bindings must say the unbind out loud. The backend inherits a *missing*
    // `dynamic` key from what is already stored, so a binding left unmentioned
    // here survives on disk and the next refresh refills the button with the
    // name and payload of an item that moved away.
    const land = (rec, wasBound) => {
      if (rec) {
        const next = { ...rec };
        if (wasBound && !Object.hasOwn(next, "dynamic")) next.dynamic = null;
        return next;
      }
      return wasBound ? { dynamic: null } : null;
    };

    const onTarget = land(source, targetBound);
    const onSource = land(target, sourceBound);
    // Read both records before writing either: on the ordinary path `from` and
    // `to` are the same object, so the first write would otherwise be the
    // second's input. An override table cannot empty out from under this — the
    // source always had a record, so something always remains.
    if (onTarget) to[targetKey] = onTarget; else delete to[targetKey];
    if (onSource) from[sourceKey] = onSource; else delete from[sourceKey];

    this._scheduleAutoSave();
    // The configuration moved, so the card must move with it: opening the slot
    // the user just filled is the answer to "where did it go". `_selectButton`
    // toggles, and the target is often the button already open, so the
    // selection is cleared first to make that call a plain select.
    this._selectedButtonIdx = -1;
    const idx = this._blueprint?.buttons?.findIndex(b => b.key === targetKey) ?? -1;
    if (idx >= 0) {
      this._selectButton(idx);
    } else {
      this._revalidateContext();
      this._editorEl = null;
      this._render();
    }
    // After the selection, because `_selectButton` may have made the target the
    // context: the source can have *been* the context and is blank now, and a
    // context pointing at a blank button keeps the face marked for a nesting
    // the executor will never perform.
    this._revalidateContext();
  },

  _isButtonAssigned(buttonKey) {
    // Deliberately the *page slot*, not the edit slot. This is the question
    // "does this position on the page do anything", and its answers feed
    // `filledCount`, which decides what a thumb says it holds and whether the
    // page is deletable. Reading it through the context would make a page with one
    // override count as filled, and a genuinely blank page undeletable.
    return this._isAssignedRecord(this._assignments[buttonKey]);
  },

  // The same question asked of one record, so the card can ask it about an
  // override without a second copy of the rules drifting from this one.
  //
  // An icon alone counts: the tile shows something, so the slot is not empty
  // and ✕ has something to clear. That is *not* the same question as "does
  // pressing this button run anything" — see `_hasRunnableAction`, which this
  // is defined in terms of so the two cannot answer differently about the parts
  // they share.
  _isAssignedRecord(assign) {
    if (!assign) return false;
    if (assign.icon) return true;
    // A long touch is something the button does, and ✕ clears it.
    if (Array.isArray(assign.longtouch) && assign.longtouch.length) return true;
    return this._hasRunnableAction(assign);
  },

  // Does this record actually *do* something when the button is pressed?
  //
  // Deliberately everything `_isAssignedRecord` accepts except the image: an
  // icon is appearance, and gating ▶ Test on it offered to run a button that
  // dispatches nothing — the device did nothing while the panel toasted
  // "Action executed ✓".
  _hasRunnableAction(assign) {
    if (!assign) return false;
    if (assign.interactions && Object.keys(assign.interactions).length > 0) return true;
    // Slider mechanics count as an assignment: a proportional slider has no
    // action_id at all, and would otherwise report itself as unconfigured.
    // `mode` must be present — ensureSliderActions() can leave a bare {} behind,
    // which is not yet a configured slider.
    const sa = assign.slider_actions;
    if (sa && sa.mode) return true;
    // The button's own config is what actually runs. Requiring the library entry
    // to exist meant a dangling action_id made the button read as unassigned —
    // which hid its own Test and ✕ controls, so it could not be cleared at all.
    if (Array.isArray(assign.config) && assign.config.length) return true;
    return !!(assign.action_id && this._actions.find(a => a.id === assign.action_id));
  },

  // =================== MOUNT HA EDITOR ===================
  async _mountEditor(containerId) {
    const container = this.shadowRoot?.querySelector(`#${containerId}`);
    if (!container) return;

    // Move the existing element rather than rebuilding it. Every render
    // replaces this container wholesale, and a fresh `ha-automation-action`
    // opens collapsed — so an autosave echo or a sibling edit would fold up the
    // action being edited. `_editorEl` is cleared wherever the editing context
    // changes, so a surviving one always belongs here.
    if (this._editorEl) {
      container.replaceChildren(this._editorEl);
      this._editorEl.hass = this._editorHass();
      this._editorEl.narrow = this._narrow;
      if (this._editorEl.actions !== this._sequence) this._editorEl.actions = this._sequence;
      this._enforceSingleAction(this._editorEl);
      return;
    }

    container.innerHTML = "";

    await this._loadHaComponents();

    if (customElements.get("ha-automation-action")) {
      const editor = document.createElement("ha-automation-action");
      editor.hass = this._editorHass();
      editor.narrow = this._narrow;
      editor.actions = this._sequence;
      editor.addEventListener("value-changed", (ev) => this._onSequenceChanged(ev));
      this._wireActionMoves(editor);
      container.appendChild(editor);
      this._editorEl = editor;
      this._enforceSingleAction(editor);
    } else {
      const ta = document.createElement("textarea");
      ta.style.cssText = "width:100%;min-height:200px;font-family:monospace;font-size:13px;padding:12px;border:1px solid var(--divider-color);border-radius:4px;background:var(--card-background-color);color:var(--primary-text-color);resize:vertical;box-sizing:border-box;";
      ta.value = JSON.stringify(this._sequence, null, 2);
      ta.addEventListener("input", () => {
        try { this._onSequenceChanged({ detail: { value: JSON.parse(ta.value) }, stopPropagation: () => {} }); } catch(e){}
      });
      container.appendChild(ta);
      container.insertAdjacentHTML("afterbegin",
        `<p style="color:var(--liza-warning-text);font-size:12px;margin-bottom:8px">${this._t("visual_editor_unavailable")}</p>`);
    }
  },

  /**
   * Take over "Move up" / "Move down" from the action rows.
   *
   * These two menu items are the only way to reorder presses without a mouse.
   * Home Assistant's drag handle needs a pointer drag, which a touch user
   * cannot perform against a scrolling page -- so on a phone the menu *is* the
   * reordering control, not a convenience beside it.
   *
   * Listened for in the *capture* phase on the editor host. The row fires
   * `move-up` composed, so it crosses the shadow boundary and reaches us on
   * the way down, before the list's own at-target handler runs; stopping it
   * there means exactly one reorder happens rather than ours and theirs both
   * landing. Taking the move over outright also makes it independent of the
   * frontend version -- the list's internals are not API, and they are where
   * the animation has to hook in.
   */
  _wireActionMoves(editor) {
    const handle = (ev, delta) => {
      const row = ev.target;
      const rows = Array.from(
        editor.shadowRoot?.querySelectorAll(".rows > ha-automation-action-row") || [],
      );
      const from = Number.isInteger(row?.index) ? row.index : rows.indexOf(row);
      const to = from + delta;
      if (from < 0 || to < 0 || to >= this._sequence.length) return;
      ev.stopPropagation();
      ev.stopImmediatePropagation();
      this._animateRowSwap(rows[from], rows[to], () => this._moveAction(from, to));
    };
    editor.addEventListener("move-up", (ev) => handle(ev, -1), true);
    editor.addEventListener("move-down", (ev) => handle(ev, 1), true);
  },

  /**
   * Slide the two rows past each other, then apply the move.
   *
   * A reorder with no motion is a list that looks identical and is not: the
   * rows are titled by what they do, so two presses swapping places reads as
   * the text having changed rather than the order. The swap is the one thing
   * that says *which* row moved and where it went -- and it matters most for
   * the touch user who reached this through the menu and never saw a drag.
   *
   * Applied on completion rather than alongside, so the animation plays
   * against a stable list: committing first would re-render the rows out from
   * under the transforms. `prefers-reduced-motion` and any browser without the
   * animation API fall straight through to the move itself; the timeout is the
   * same guarantee for a row torn down mid-flight, since a cancelled animation
   * never reports finishing and the reorder must not be lost with it.
   */
  _animateRowSwap(a, b, done) {
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    if (reduce || !a || !b || typeof a.animate !== "function") { done(); return; }
    const dy = b.getBoundingClientRect().top - a.getBoundingClientRect().top;
    const opts = { duration: 180, easing: "ease-in-out", fill: "forwards" };
    const up = a.animate([{ transform: "translateY(0)" }, { transform: `translateY(${dy}px)` }], opts);
    const down = b.animate([{ transform: "translateY(0)" }, { transform: `translateY(${-dy}px)` }], opts);
    let settled = false;
    const finish = () => {
      if (settled) return;
      settled = true;
      done();
      // Held until the rows have re-rendered in their new order. Dropping the
      // transforms any earlier snaps both rows back to where they started for
      // a frame, which is the flicker the animation exists to avoid.
      requestAnimationFrame(() => { try { up.cancel(); down.cancel(); } catch (e) {} });
    };
    up.addEventListener("finish", finish);
    setTimeout(finish, opts.duration + 80);
  },

  /**
   * Move one action to another position and commit it.
   *
   * Routed through `_onSequenceChanged` rather than written straight to the
   * assignment, because a reorder is not just a new list: the presses carry
   * icons and tooltips that have to travel with them, and that handler is
   * where `_applyCycle` does it. A drag already arrives this way, so the menu
   * and the handle end in the same place.
   *
   * Focus returns to the row that moved. It was the menu's anchor and the
   * menu is now gone, so without this a keyboard user is dropped at the top of
   * the document after every single step.
   */
  _moveAction(from, to) {
    const next = this._sequence.slice();
    const [item] = next.splice(from, 1);
    next.splice(to, 0, item);
    if (this._editorEl) this._editorEl.actions = next;
    this._onSequenceChanged({ detail: { value: next }, stopPropagation: () => {} });
    requestAnimationFrame(() => {
      const rows = this._editorEl?.shadowRoot?.querySelectorAll(".rows > ha-automation-action-row");
      rows?.[to]?.focus?.();
    });
  },

  // Whether this remote's settings (the gear tab) have *section* on. Off until
  // they are loaded, so a feature never flickers into view while the panel is
  // still asking the backend what the remote is set to.
  _featureEnabled(section) {
    return this._textSettings?.settings?.[section]?.enabled === true;
  },

  _longtouchEnabled() {
    return this._featureEnabled("longtouch");
  },

  // Whether a button may be given an options page. It is opened by the long
  // touch, so that switch has to be on as well.
  _optionsFeatureEnabled() {
    return this._longtouchEnabled() && this._featureEnabled("options");
  },

  // Whether buttons on this remote may carry a toggle. Gates the editor section
  // only; the backend applies the same switch to what the remote actually does,
  // and neither side strips a stored block, so turning it off hides the
  // configuration rather than losing it.
  _toggleFeatureEnabled() {
    return this._featureEnabled("toggle");
  },

  /**
   * Whether this button's action list means "one action per press".
   *
   * A cycle is a list of actions run one at a time, which is the list
   * `ha-automation-action` already draws -- so the editor *is* the cycle
   * editor, and the second action a user adds is the second press. That
   * reading is only on where the remote's Buttons setting asks for it; with it
   * off the editor keeps the single-action cap and behaves as it always did.
   *
   * Grid buttons only: a slider is a proportional control with no press to
   * count, so there is nothing for a cycle to advance on.
   */
  _cycleEnabled(key) {
    return !!key && isGridBtn(key) && !!this._toggleFeatureEnabled?.();
  },

  /**
   * One button's presses, flattened into the single list the editor shows.
   *
   * `config` is press 1 and `toggle.rules[0]` mirrors it, so the later presses
   * are `rules[1..]`. A button with no block is a cycle of one and yields just
   * its own action, which is what makes this safe to use everywhere `config`
   * used to be read into `_sequence`.
   *
   * A button that cannot cycle yields only its own action even if a block is
   * stored. The feature switch hides a cycle rather than deleting it, so the
   * presses survive being turned off -- but while it is off the editor has the
   * single-action cap on, and handing it a list it is forbidden to show would
   * mean the card and the remote disagreed about what the button does.
   */
  _cycleSequence(assign, key = this._selectedButton?.key) {
    const own = Array.isArray(assign?.config) ? assign.config : [];
    const rules = assign?.toggle?.rules;
    if (!this._cycleEnabled(key)) return [...own];
    if (!Array.isArray(rules) || rules.length < 2) return [...own];
    return [...own, ...rules.slice(1).flatMap(
      (r) => (Array.isArray(r?.config) ? r.config : []))];
  },

  /**
   * What the *button itself* runs: press 1, never the whole cycle.
   *
   * `config` is read by everything that asks what a button is -- its subject
   * entity, its label, its library action, the face it draws -- and it is also
   * what the remote falls back to when the toggle feature is switched off. Let
   * the whole cycle into it and turning the feature off would make one press
   * fire every step at once.
   */
  _clickSequence() {
    if (!this._cycleEnabled(this._selectedButton?.key)) return this._sequence;
    return this._sequence.length ? [this._sequence[0]] : [];
  },

  // The long-touch steps of the selected button. One shared empty list when
  // there are none, so the identity test that keeps the editor from being
  // reset (and folded up) on every render holds for an empty button too.
  _longtouchSequence() {
    const key = this._selectedButton?.key;
    const steps = key ? this._editAssign(key)?.longtouch : null;
    if (Array.isArray(steps) && steps.length) return steps;
    return this._noLongtouch || (this._noLongtouch = []);
  },

  /**
   * The editor for the action a long touch runs, below the click's.
   *
   * Reused exactly while the click editor is: that one is cleared wherever the
   * editing context changes, and a long-touch editor built beside a different
   * click editor belongs to another button.
   */
  async _mountLongtouchEditor(containerId) {
    const container = this.shadowRoot?.querySelector(`#${containerId}`);
    if (!container) return;
    const sequence = this._longtouchSequence();
    if (this._longEditorEl && this._editorEl && this._longEditorOwner === this._editorEl) {
      container.replaceChildren(this._longEditorEl);
      this._longEditorEl.hass = this._editorHass();
      this._longEditorEl.narrow = this._narrow;
      if (this._longEditorEl.actions !== sequence) this._longEditorEl.actions = sequence;
      this._enforceSingleAction(this._longEditorEl);
      return;
    }
    container.innerHTML = "";
    this._longEditorEl = null;
    await this._loadHaComponents();
    if (!customElements.get("ha-automation-action")) return;
    const editor = document.createElement("ha-automation-action");
    editor.hass = this._editorHass();
    editor.narrow = this._narrow;
    editor.actions = sequence;
    editor.addEventListener("value-changed", (ev) => this._onLongtouchChanged(ev));
    container.appendChild(editor);
    this._longEditorEl = editor;
    this._longEditorOwner = this._editorEl;
    this._enforceSingleAction(editor);
  },

  _onLongtouchChanged(ev) {
    ev.stopPropagation();
    const value = ev.detail?.value;
    const key = this._selectedButton?.key;
    if (!Array.isArray(value) || !key) return;
    // One step, like the click: the editor below it is a single action.
    if (value.length) {
      this._editAssignEnsure(key).longtouch = [value[0]];
    } else {
      const assign = this._editAssign(key);
      if (assign) delete assign.longtouch;
    }
    const sequence = this._longtouchSequence();
    if (this._longEditorEl) {
      if (this._longEditorEl.actions !== sequence) this._longEditorEl.actions = sequence;
      this._enforceSingleAction(this._longEditorEl);
    }
    this._scheduleAutoSave();
    this._refreshSVG();
  },

  /**
   * `hass` for the action editor, with every internal command narrowed to this device.
   *
   * Two narrowings, both driven by the registry rather than by any one
   * command's name, so a command added to the backend needs no change here:
   *
   * - `target` is dropped. The service declares a device target so it can be
   *   found under a lizaIP device in the action dialog. Here the device is not
   *   in question — the panel is editing one remote's button — so a device
   *   picker would only offer a way to point the button at a remote it is not
   *   on. Dropped rather than pre-filled: a step with no target runs on
   *   whichever remote it sits on, which is what a button means.
   * - A parameter naming a target gets a dropdown of this device's own options.
   *   The global schema pools every device's pages, because one description is
   *   registered per service and the standalone automation editor has no
   *   device context.
   * - Everything else is hidden. One field per target, so there is no second
   *   field able to disagree with the dropdown, and the device is the one the
   *   button sits on.
   *
   * The dropdown carries the target's *id* and shows its name. Two pages are
   * allowed to share a name, and the backend rightly refuses such a name as
   * ambiguous — so a name-valued dropdown can offer two identical entries that
   * both disarm the button, with the id field that used to disambiguate them
   * now hidden. An id is also unaffected by the page being renamed. The user
   * still only ever reads and picks a name.
   *
   * `ha-service-control` reads `hass.services` and memoises on its identity, so
   * the returned object must be stable — a fresh one per render would re-render
   * the form on every keystroke.
   */
  _editorHass() {
    const base = this._editorHassBase();
    const send = base?.services?.lizaip?.send_ir;
    if (!send) return base;
    // The remote is the one the button sits on, so the action offers neither a
    // remote nor a target: only an IR key button (an IR code is left to automations).
    // Keyed on the services alone: `base` is new on every state tick.
    const cached = this._irHassCache;
    if (cached?.services === base.services) {
      if (cached.hass === base) return cached.whole;
      const whole = { ...base, services: cached.whole.services };
      this._irHassCache = { ...cached, hass: base, whole };
      return whole;
    }
    const { target: _t, via: _v, device_id: _d, key: _k, config_entry_id: _c, ...rest } = send;
    const fields = {
      entity_id: { required: true, selector: { entity: { filter: { integration: "lizaip", domain: "button" } } } },
    };
    const patched = { send_ir: { ...rest, fields } };
    const lizaip = { ...base.services.lizaip, ...patched };
    const whole = { ...base, services: { ...base.services, lizaip } };
    this._irHassCache = { services: base.services, hass: base, whole };
    return whole;
  },

  _editorHassBase() {
    const hass = this._hass;
    const registered = (this._internalCommands || []).filter(
      (cmd) => hass?.services?.lizaip?.[(cmd.service || "").split(".")[1]],
    );
    if (!registered.length) return hass;

    const pages = this._pages || [];

    // What a step already stores decides which spelling its dropdown speaks,
    // so a button written before the dropdown moved to ids keeps showing its
    // page instead of going blank. New steps store nothing yet and get an id.
    const storedKey = (service, keys) => {
      for (const step of this._sequence || []) {
        if ((step?.action || step?.service) !== service) continue;
        for (const k of keys) {
          const v = step?.data?.[k];
          if (v !== undefined && v !== null && v !== "") return k;
        }
      }
      return null;
    };

    const plan = registered.map((cmd) => {
      const declared = hass.services.lizaip[(cmd.service || "").split(".")[1]]?.fields || {};
      const params = cmd.target_params || [];
      const idKey = params.find((p) => p.type === "page_id")?.key;
      const nameKey = params.find((p) => p.type === "page_name")?.key;
      // A spelling the service no longer declares cannot be the picker: the
      // dropdown is grafted onto a field of the schema, so choosing one that
      // is not there would leave the step with no target control at all. A
      // button stored against a withdrawn spelling falls back to the one that
      // is still offered.
      const offered = [idKey, nameKey].filter((k) => k && declared[k]);
      const inUse = storedKey(cmd.service, offered);
      return { cmd, idKey, picker: inUse || offered[0] || null };
    });

    // Keyed on what the dropdowns are made of, not on `hass`.
    //
    // Home Assistant builds a new `hass` on every state change but keeps one
    // `services` object until a service actually changes, so this hits on the
    // ticks that used to miss -- and `ha-service-control` memoises on
    // `hass.services`, which therefore now holds still instead of being
    // replaced several times a second while the user types.
    const key = pages.map((p) => `${p.id}\u0000${this._pageLabel(p)}\u0000${this._pageDisplayLine(p)}`).join("\u0001")
      + "\u0002" + plan.map((p) => `${p.cmd.service}\u0000${p.picker ?? ""}`).join("\u0001");
    const cached = this._editorHassCache;
    if (cached?.key === key && cached?.fromServices === hass.services) {
      // Same `hass` as well, so the whole object can be handed back -- which
      // some callers compare by identity.
      if (cached.hass === hass) return cached.whole;
      // Only the services are reused: the caller wants this tick's states.
      const whole = { ...hass, services: cached.patchedServices };
      this._editorHassCache = { ...cached, hass, whole };
      return whole;
    }

    // Two spellings of the same list: ids to store, names to read. Both show
    // "Page 3/9 (#24) · Title" -- an HA dropdown option is one line, so the
    // title follows the position rather than sitting under it. The by-name
    // value stays the bare name: that is what gets stored and resolved.
    const byId = pages.map((page) => ({ value: String(page.id), label: this._pageDisplayLine(page) }));
    const byNameOptions = pages.map((page) => ({ value: this._pageLabel(page), label: this._pageDisplayLine(page) }));

    const lizaip = { ...hass.services.lizaip };
    for (const { cmd, picker, idKey } of plan) {
      const options = picker === idKey ? byId : byNameOptions;
      const name = cmd.service.split(".")[1];
      const svc = lizaip[name];
      // Every other way of naming the same target goes. The dropdown is the
      // answer, so a second field could only ever disagree with it. A command
      // with no target params keeps its fields — they are its input, not a
      // target.
      const hidden = new Set([
        "config_entry_id",
        ...(picker
          ? (cmd.target_params || []).map((p) => p.key).filter((k) => k !== picker)
          : []),
      ]);

      const fields = {};
      for (const [field, spec] of Object.entries(svc.fields || {})) {
        if (hidden.has(field)) continue;
        fields[field] = field === picker
          ? {
              ...spec,
              // The one field left, so it carries the requiredness of the
              // target however the schema spread it across the spellings.
              required: true,
              // Free text only where it is the sole way to show a value the
              // list no longer has — a page since deleted. Offering it
              // otherwise just invites a typo that resolves to nothing.
              selector: {
                select: {
                  options,
                  custom_value: !options.length,
                  mode: "dropdown",
                },
              },
            }
          : spec;
      }
      const { target: _unusedTarget, ...rest } = svc;
      lizaip[name] = { ...rest, fields };
    }

    const services = { ...hass.services, lizaip };
    const whole = { ...hass, services };
    // `fromServices` is what HA handed us and what the next call compares
    // against; `patchedServices` is the rewritten copy handed back.
    this._editorHassCache = { hass, fromServices: hass.services, key, patchedServices: services, whole };
    return whole;
  },

  /**
   * Hold the click editor to one action -- unless that button cycles.
   *
   * The cap is one injected stylesheet hiding Home Assistant's own "add" and
   * overflow controls, plus a proxy button of ours that clicks the hidden one.
   * A cycle is a list of actions run one per press, which is exactly the list
   * this editor draws, so there the proxy stays and keeps offering more; for
   * everything else it goes away once the button has its one action.
   *
   * HA's own button is hidden in *every* state, cycle included, and the proxy
   * is the only add control the card ever shows. That is a wording decision as
   * much as a template one: the button that adds a press should say so, and HA's
   * lives in a shadow root we cannot translate. It also keeps the control in
   * one place instead of moving from below the list to inside it the moment a
   * first action appears.
   *
   * The proxy is still hidden for a blank non-cycling button's second action,
   * because the first action is what makes a button a button and a second one
   * would never run.
   *
   * Scoping does the rest. The stylesheet lives in this editor's shadow root,
   * so it never reached the `ha-button-menu` inside each action *row* -- which
   * is why a single action already has its own overflow menu, and why a cycle
   * keeps HA's own row menus and drag handles.
   *
   * `.buttons` is the one selector that still matters: `ha-automation-action`
   * renders its Add-action button as `<div class="buttons"><ha-button>` inside
   * its `<ha-sortable>`, so hiding that div is the cap and the proxy's click
   * target is the `ha-button` inside it -- hidden by `visibility`, which still
   * takes a programmatic click. `.link-button-row` and `ha-button-menu` are
   * kept beside it because they were the shape of the same control on earlier
   * frontends, back to the 2026.11.0 floor `hacs.json` asks for.
   */
  _enforceSingleAction(editor) {
    const STYLE_ID = "liza-single-action";
    const NUM_STYLE_ID = "liza-press-numbers";
    const GAP_STYLE_ID = "liza-action-gaps";
    // The action cards space themselves, inside this shadow root, on a step of
    // their own -- so the one list on the card that is not ours was the one
    // list with a different rhythm. Reached the same way the move buttons are
    // (see `_wireActionMoves`): the internals are not API, but they are where
    // the spacing is. Written as gap plus zeroed margins rather than as a
    // margin of our own, so it lands on the same value whichever of the two
    // the installed frontend happens to use.
    const GAP_CSS = `
      .rows { display: flex; flex-direction: column; gap: var(--liza-field-gap, 16px); }
      .rows > * { margin-top: 0 !important; margin-bottom: 0 !important; }`;
    const HIDE_CSS = `.link-button-row, ha-button-menu, .buttons { visibility:hidden!important; height:0!important; overflow:hidden!important; margin:0!important; padding:0!important; }`;
    // Number each action card with the press that runs it.
    //
    // Hung off `.handle` rather than the row, and that is not a preference.
    // `ha-automation-action-row`'s shadow root contains exactly one slot --
    // `<slot name="icons">` -- and no default slot, so a `::before` on the row
    // host would be an unslotted light-DOM child and would never be painted.
    // The handle is a plain `<div class="handle" slot="icons">` that Home
    // Assistant renders into that very slot, it has no shadow root of its own,
    // and it sits in this editor's root where our stylesheet can reach it. So
    // it is the one node here that can carry a counter and show it.
    //
    // Reading the counter off the same element that increments it keeps the
    // numbering in DOM order for free, which is the order the presses run in,
    // which is the order HA's own drag-and-drop rewrites.
    //
    // The handle already means "this row has a position in a list"; putting
    // the position on it says which one. Muted and unfilled, in the same ink
    // as the drag glyph beside it, so it reads as part of the handle rather
    // than as a badge stuck on the card -- a filled pill says "status" or
    // "count", and this is neither. Tabular figures so the cards do not shift
    // as the count passes nine.
    const NUM_CSS = `
      .rows { counter-reset: liza-press; }
      .rows .handle { counter-increment: liza-press; gap: 2px; }
      .rows .handle::before {
        content: counter(liza-press);
        color: var(--liza-muted-text, var(--secondary-text-color, #727272));
        /* The size the appearance rail numbers its presses at. The two lists
           number the same presses, so a number in one has to look like the
           same kind of thing as the number beside it in the other. */
        font-size: calc(13px * var(--ha-font-size-scale, 1));
        font-weight: 600;
        font-variant-numeric: tabular-nums;
        line-height: 1;
        font-family: var(--paper-font-body1_-_font-family, inherit);
      }`;
    const inject = () => {
      const sr = editor.shadowRoot;
      if (!sr) return false;
      const styleEl = this._ensureShadowStyle(sr, STYLE_ID, HIDE_CSS);
      const numEl = this._ensureShadowStyle(sr, NUM_STYLE_ID, NUM_CSS);
      this._ensureShadowStyle(sr, GAP_STYLE_ID, GAP_CSS);
      sr.querySelector("#liza-fab-style")?.remove();
      sr.querySelector("#liza-btn-style")?.remove();
      const isLong = editor === this._longEditorEl;
      const sequence = isLong ? this._longtouchSequence() : this._sequence;
      const hasAction = sequence && sequence.length > 0;
      // Long touch runs one action, always: it is a second gesture on the same
      // button, not a second press of the first one.
      const cycling = !isLong && hasAction && this._cycleEnabled(this._selectedButton?.key);
      // Home Assistant's own Add-action button stays hidden in every state now,
      // and our proxy clicks it. It used to take over once a cycle had its
      // first action, which meant the control that adds a press was labelled
      // "Add action" -- true of the dialog it opens, silent about what the new
      // action becomes, and in HA's shadow root where we cannot translate it.
      // One button in both states also means one position: below the list,
      // where the empty-state button already sat.
      styleEl.disabled = false;
      // Only a cycle has presses to number. A plain button's single action is
      // not "press 1 of 1", and a long touch is a different gesture, not a
      // step -- numbering either would invent an order that is not there.
      numEl.disabled = !cycling || sequence.length < 2;
      let btn = editor.parentElement?.querySelector(".liza-add-action-btn");
      if (!btn) {
        btn = document.createElement("button");
        btn.className = "liza-add-action-btn";
        btn.addEventListener("click", () => {
          const nativeBtn = sr.querySelector(".buttons ha-button") || sr.querySelector("ha-button-menu");
          if (nativeBtn) nativeBtn.click();
        });
        editor.parentElement?.appendChild(btn);
      }
      // Set on every pass, not just on creation: the same button now says two
      // different things, and which one depends on state that changes under it.
      //
      // "Press", not "action". The list above is a list of presses -- that is
      // what the card calls them, what the chips count and what the rows below
      // are titled -- and "action" is only how one is built. "Next" because
      // this always appends: the new press runs after every press already
      // there, which is the one thing a user cannot tell from a button that
      // just says "add".
      const label = this._t(this._addActionLabelKey({ isLong, cycling }));
      const wanted = `+ ${label}`;
      if (btn.textContent !== wanted) btn.textContent = wanted;
      // Shown while the button has no action at all -- the first action is what
      // makes a button a button -- and then again only for a cycle, which is
      // the one kind that runs more than one. For everything else the cap is
      // the point: a second action would never run.
      btn.style.display = this._addActionVisible({ hasAction, cycling }) ? "" : "none";
      return true;
    };
    if (!inject()) {
      let tries = 0;
      const id = setInterval(() => { if (inject() || ++tries > 30) clearInterval(id); }, 100);
    }
    editor.style.cssText = "";
  },

  _ensureShadowStyle(sr, id, css) {
    let el = sr.querySelector(`#${id}`);
    if (!el) {
      el = document.createElement("style");
      el.id = id;
      el.textContent = css;
      sr.appendChild(el);
    }
    return el;
  },
};
