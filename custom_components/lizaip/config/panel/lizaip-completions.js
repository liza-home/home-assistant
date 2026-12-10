/**
 * Icon provider discovery/sync, composite source-part parsing, and
 * icon/history/variable autocomplete helpers for the lizaIP config panel.
 */

const ICON_SUGGESTION_LIMIT = 50;

/**
 * The icon names HA itself offers for *set*, from the lists its own icon
 * picker reads: the frontend's `mdi` list, or the registered provider's
 * `getIconList()`. Logos come from imgserv's bundled and user directories.
 * Asked each time, not cached here: the browser caches the
 * static file and a provider keeps its list in memory.
 */
export async function iconNameList(set, hass) {
  const toNames = (list) => (Array.isArray(list) ? list : [])
    .map((i) => (typeof i === "string" ? i : i?.name))
    .filter(Boolean);
  if (set === "mdi") {
    const res = await fetch("/static/mdi/iconList.json");
    return res.ok ? toNames(await res.json()) : [];
  }
  if (set === "logo") {
    return hass.callWS({ type: "lizaip_config/list_logos" });
  }
  const getIconList = customIconRegistry()[set]?.getIconList;
  return typeof getIconList === "function" ? toNames(await getIconList()) : [];
}

/** HA's custom icon registry, as its own `custom_icons.ts` reads it. */
function customIconRegistry() {
  return globalThis.customIcons || globalThis.parent?.customIcons || {};
}

/**
 * The built-in `mdi` and imgserv's `logo`, plus each provider a plugin
 * registered in `window.customIcons` (`phu` from custom-brand-icons, `hue`,
 * ...) that can list its icons.
 */
export function iconProviders() {
  const custom = Object.keys(customIconRegistry())
    .filter((k) => typeof customIconRegistry()[k]?.getIconList === "function");
  return ["mdi", "logo", ...custom.filter((k) => k !== "mdi" && k !== "logo")];
}

/** imgserv's own source types; a browser icon set by one of these names never shadows it. */
const NATIVE_SOURCE_TYPES = new Set(["mdi", "logo", "text", "media"]);

/**
 * The extra icon set *value* is drawn from (`"hue"` for `hue:bulb`), or "".
 * One a plugin registered in the browser that imgserv has no renderer of its
 * own for: the panel uploads its shapes (`uploadCustomIcon`), imgserv draws
 * them from those.
 */
export function customIconSet(value) {
  const m = /^([a-z0-9_-]+):/.exec(String(value ?? "").trim());
  if (!m || NATIVE_SOURCE_TYPES.has(m[1])) return "";
  return typeof customIconRegistry()[m[1]]?.getIcon === "function" ? m[1] : "";
}

/** A monochrome icon (`mdi:`, `phu:` or another extra set): drawn in the tint. */
export function isIconSource(value) {
  const v = String(value ?? "").trim();
  return v.startsWith("mdi:") || v.startsWith("phu:") || !!customIconSet(v);
}

/** The upload entry for one shape, as `getIcon` gives it; null when it has none. */
async function customIconEntry(prefix, name) {
  try {
    const icon = await customIconRegistry()[prefix]?.getIcon?.(name);
    if (!icon?.path) return null;
    const entry = { prefix, name, path: String(icon.path) };
    if (icon.secondaryPath) entry.secondary_path = String(icon.secondaryPath);
    if (icon.viewBox) entry.view_box = String(icon.viewBox);
    return entry;
  } catch (e) {
    return null;
  }
}

/**
 * Hand imgserv the shape behind *value* (`hue:bulb`), which only the browser
 * can look up. A name with a template in it is made up at run time; imgserv
 * notes it when the remote asks, and `syncCustomIcons` fills it in.
 */
export async function uploadCustomIcon(hass, value) {
  const prefix = customIconSet(value);
  if (!prefix || !hass?.callWS) return;
  const name = String(value).trim().slice(prefix.length + 1).split("?")[0];
  if (!name || /[{}]/.test(name)) return;
  const entry = await customIconEntry(prefix, name);
  if (!entry) return;
  try {
    await hass.callWS({ type: "lizaip_config/store_custom_icons", icons: [entry] });
  } catch (e) { /* the remote shows the words until the next sync */ }
}

/** Shapes already handed to imgserv in this browser session. */
const _ensured = new Set();

/**
 * Make sure imgserv can draw *value* before anything asks it to.
 *
 * Saving an icon uploads it, but a value saved by an older version -- or one a
 * variable made up -- was never offered, and imgserv answers 404 for a shape it
 * does not have. Every preview and every tile goes through here, so the panel
 * drawing a set's icon is itself what teaches imgserv to draw it.
 *
 * Once per session per name: the answer cannot change while the plugin that
 * supplies it stays loaded, and a suggestion list redraws on every keystroke.
 * *onUploaded* runs after the shape is in place, for the images that asked for
 * it too early and came back empty.
 */
export function ensureCustomIcon(hass, value, onUploaded) {
  const key = customIconKey(value);
  if (!key || !hass?.callWS || _ensured.has(key)) return;
  _ensured.add(key);
  uploadCustomIcon(hass, value).then(() => onUploaded?.(key));
}

/** `"hue:bulb"` for a drawable extra-set value, else `""` (no query, no template). */
export function customIconKey(value) {
  const prefix = customIconSet(value);
  if (!prefix) return "";
  const name = String(value).trim().slice(prefix.length + 1).split("?")[0];
  return !name || /[{}]/.test(name) ? "" : `${prefix}:${name}`;
}

/**
 * Tell imgserv which extra icon sets the browser has, and upload the shapes
 * the remote asked for that it did not have yet.
 */
export async function syncCustomIcons(hass) {
  if (!hass?.callWS) return;
  const registry = customIconRegistry();
  const prefixes = Object.keys(registry)
    .filter((k) => !NATIVE_SOURCE_TYPES.has(k) && typeof registry[k]?.getIcon === "function");
  try {
    const { missing = [] } = await hass.callWS({ type: "lizaip_config/sync_custom_icons", prefixes }) || {};
    const icons = (await Promise.all(missing.map(({ prefix, name }) => customIconEntry(prefix, name))))
      .filter(Boolean);
    if (icons.length) await hass.callWS({ type: "lizaip_config/store_custom_icons", icons });
  } catch (e) { /* an older backend, or none: nothing to keep in step */ }
}

/**
 * The source types imgserv draws itself; mirrors `PART_SOURCE_TYPES` in
 * `imgserv/const.py`. Only one of these, or a registered icon set, starts a
 * part -- "Go to page: Sonos" is one phrase, not a `page:` source.
 */
const PART_SOURCE_TYPES = new Set(["mdi", "logo", "text", "media", "ref", "history", "phu"]);

/**
 * A picture written as a bare address -- an HA path or an http(s) URL; mirrors
 * `is_address` in `imgserv/const.py`. It is a part of its own, as `media:` is.
 */
const isAddress = (word) => /^(?:\/\S|https?:\/\/)/i.test(word);

/** Whether *word* names a source, and so starts a part of its own. */
const isPartStart = (word) => {
  if (isAddress(word)) return true;
  const m = /^([a-z][a-z0-9_]*):/.exec(word);
  return !!m && (PART_SOURCE_TYPES.has(m[1]) || !!customIconSet(word));
};

/** Whether *part* is a slug subject still holding nothing but its slug: any
 * source but `text:` -- an icon of any set, a logo, a graph, a picture. */
const isSlugPart = (part) =>
  (isAddress(part) || (isPartStart(part) && !part.startsWith("text:")))
  && !part.includes(" ");

/**
 * Where each part of a composite *value* begins and ends, in order.
 *
 * The panel's reading of `split_source_parts` in `imgserv/source_parse.py`, kept as
 * spans because the suggestion list must know which part the caret is in to
 * replace that one and leave the rest of the title standing.
 */
export function sourcePartSpans(value) {
  const text = String(value ?? "");
  const words = [...text.matchAll(/\S+/g)].map((m) => ({ text: m[0], start: m.index }));
  if (!words.length) return [];
  const spans = [{ start: words[0].start, end: words[0].start + words[0].text.length }];
  const textOf = (span) => text.slice(span.start, span.end);
  for (let i = 1; i < words.length; i++) {
    const { text: word, start } = words[i];
    const last = spans[spans.length - 1];
    if (isPartStart(word) || isSlugPart(textOf(last))) {
      spans.push({ start, end: start + word.length });
    } else {
      last.end = start + word.length;
    }
  }
  return spans.map((s) => ({ ...s, text: textOf(s) }));
}

/**
 * The span of the part *caret* sits in, or null when it sits in none: between
 * two parts, or past the last, is a part not typed yet and nothing to offer.
 */
export function partSpanAt(value, caret) {
  const text = String(value ?? "");
  const at = Number.isInteger(caret) ? caret : text.length;
  return sourcePartSpans(text).find((s) => at >= s.start && at <= s.end) || null;
}

/**
 * Split *value* into the parts drawn side by side, in order -- the mirror of
 * `split_source_parts` in `imgserv/source_parse.py`, which states the rule.
 */
export function splitSourceParts(value) {
  return sourcePartSpans(value).map(
    (part, i) => (i > 0 && !isPartStart(part.text) ? `text:${part.text}` : part.text),
  );
}

/** `{set, term}` once *value* starts with a registered icon prefix, else null. */
export function iconQuery(value, providers = iconProviders()) {
  const m = /^([a-z0-9_-]+):([^?]*)$/.exec(String(value ?? "").trimStart());
  return m && providers.includes(m[1]) ? { set: m[1], term: m[2].trim().toLowerCase() } : null;
}

/** The entity being typed after `history:` (lowercased, maybe ""), or null. */
export function historyQuery(value) {
  const m = /^history:([^?]*)$/.exec(String(value ?? "").trimStart());
  return m ? m[1].trim().toLowerCase() : null;
}

/** Names containing *term*, those starting with it first, at most a screenful. */
export function matchIconNames(names, term, limit = ICON_SUGGESTION_LIMIT) {
  if (!term) return names.slice(0, limit);
  const starts = [];
  const contains = [];
  for (const n of names) {
    const i = n.toLowerCase().indexOf(term);
    if (i === 0) starts.push(n);
    else if (i > 0) contains.push(n);
    if (starts.length >= limit) break;
  }
  return starts.concat(contains).slice(0, limit);
}

/**
 * The `${…` the caret sits inside, or null.
 *
 * A variable is `${domain.object_id}` or `${domain.object_id.attribute}`, so
 * what is typed so far is either an entity id (`stage: "entity"`, `term` the
 * text since the `${`) or, once a second dot has been typed, an attribute of
 * the entity before it (`stage: "attribute"`). `start` is where the `${` begins
 * and `end` the caret, the span a pick replaces. Anything that cannot become a
 * variable -- a closed `${…}`, a space-separated phrase, `${_state}` -- gives null.
 */
export function variableQuery(value, caret) {
  const text = String(value ?? "");
  const end = Number.isInteger(caret) ? caret : text.length;
  const before = text.slice(0, end);
  const start = before.lastIndexOf("${");
  if (start < 0) return null;
  let inside = before.slice(start + 2).trimStart();
  // In a calculation (`${round(`, `${sensor.a * `, `${(sensor.a + `) the variable
  // is what follows the last operator, bracket or comma. `entityStart` says
  // where it begins so a pick can leave the rest standing, and `func` names
  // the function the calculation opens with.
  let func;
  let entityStart;
  if (/[-+*/%(,]/.test(inside)) {
    if (!/^[\w\s.+\-*/%(),]*$/.test(inside)) return null;
    const wrapped = /^([A-Za-z_]\w*)\s*\(/.exec(inside);
    if (wrapped && VARIABLE_FUNCTIONS.includes(wrapped[1].toLowerCase())) func = wrapped[1].toLowerCase();
    const raw = inside.slice(Math.max(...[..."-+*/%(,"].map((c) => inside.lastIndexOf(c))) + 1).trimStart();
    entityStart = end - raw.length;
    inside = raw;
  }
  if (!/^[A-Za-z0-9_.]*$/.test(inside)) return null;
  const parts = inside.split(".");
  if (parts.length > 3) return null;
  const query = parts.length === 3
    ? { stage: "attribute", entity: `${parts[0]}.${parts[1]}`.toLowerCase(), term: parts[2].toLowerCase(), start, end }
    : { stage: "entity", entity: "", term: inside.toLowerCase(), start, end };
  if (entityStart !== undefined) Object.assign(query, func ? { func, entityStart } : { entityStart });
  return query;
}

/** The functions a variable can be wrapped in, in the order they are offered. */
const VARIABLE_FUNCTIONS = ["round", "min", "max", "abs"];

/** Function names starting with *term*, as list entries ending in `(`. */
export function matchFunctions(term) {
  return VARIABLE_FUNCTIONS.filter((f) => f.startsWith(term)).map((f) => ({ id: `${f}(`, name: "function" }));
}

/**
 * Entities matching *term*, best first: id starts with it, id contains it,
 * then friendly name contains it. `states` is `hass.states`.
 */
export function matchEntities(states, term, limit = ICON_SUGGESTION_LIMIT) {
  const ids = Object.keys(states || {}).sort();
  if (!term) return ids.slice(0, limit).map((id) => ({ id, name: states[id]?.attributes?.friendly_name || "" }));
  const starts = [];
  const contains = [];
  const byName = [];
  for (const id of ids) {
    const name = states[id]?.attributes?.friendly_name || "";
    const i = id.indexOf(term);
    if (i === 0) starts.push({ id, name });
    else if (i > 0) contains.push({ id, name });
    else if (String(name).toLowerCase().includes(term)) byName.push({ id, name });
  }
  return starts.concat(contains, byName).slice(0, limit);
}

/** Names of *entity*'s attributes that hold a plain value and match *term*. */
export function matchAttributes(states, entity, term, limit = ICON_SUGGESTION_LIMIT) {
  const attrs = states?.[entity]?.attributes || {};
  const names = Object.keys(attrs).filter((k) => {
    const v = attrs[k];
    return v !== null && typeof v !== "object";
  }).sort();
  return matchIconNames(names, term, limit);
}

/**
 * The panel-side label tokens offered for *term*, as list entries.
 *
 * `${_state}`, `${_queue.…}` and friends are not the backend's variables: they are
 * filled in here, by `_substituteTooltipTokens`, which is why they were missing
 * from this list for as long as it was built out of `hass.states`. *tokens* is
 * the already-gated set the field was wired with — which token can say
 * anything depends on the button, not on the text being typed, so that verdict
 * is reached once at the call site rather than re-derived per keystroke.
 */
export function matchTooltipTokens(term, tokens) {
  if (!Array.isArray(tokens) || !tokens.length) return [];
  const needle = String(term || "").toLowerCase();
  return tokens
    .filter((t) => typeof t?.id === "string" && t.id.toLowerCase().startsWith(needle))
    .map((t) => ({ id: t.id, name: t.name || "" }));
}

/**
 * `${_device.media_title_prev}` and friends: the page player's queue, read as
 * if the neighbouring tracks were attributes of the player. Mirrors
 * `DEVICE_QUEUE_ATTRIBUTES` in `config/media_queue/alias.py`.
 */
const DEVICE_QUEUE_ATTRIBUTES = {
  media_title_prev: "prev_song",
  media_title_next: "next_song",
  media_artist_prev: "prev_artist",
  media_artist_next: "next_artist",
};

/**
 * What `${_device.…}` can ask about the device rather than about its state.
 * Mirrors `DEVICE_FACTS` in `shared/tokens.py`: offered on every page, in
 * alphabetical order, which is the order the editor offers them in.
 *
 * `friendly_name` says what `${_device}` says, and both are offered.
 */
export const DEVICE_FACTS = [
  "area_name", "friendly_name", "label_names",
  "manufacturer", "model", "sw_version",
];

/**
 * One of `DEVICE_FACTS` as the whole variable, mirroring
 * `DEVICE_FACT_TOKEN_RE`. A fresh one each time: a global regexp remembers
 * where it got to, and one shared between callers would start reading from
 * the middle.
 */
export function deviceFactTokenRe() {
  return new RegExp(`\\$\\{\\s*_device\\.(${DEVICE_FACTS.join("|")})\\s*\\}`, "g");
}

/** `entity.attribute` -- or, for a queue name above, its queue sensor's. */
export function deviceAttribute(entity, attribute) {
  const mapped = DEVICE_QUEUE_ATTRIBUTES[String(attribute).toLowerCase()];
  return mapped ? `sensor.${entity.split(".").slice(1).join(".")}_queue.${mapped}` : `${entity}.${attribute}`;
}

/**
 * `${_device}` and `${_device.attribute}` matching *term*, for a field that
 * knows its page's device (*device*: `{entity, name, facts}`); else nothing.
 * The attributes are the page entity's, under the alias; each fact is
 * offered with what it says beside it, `model` with its `BSB002`.
 */
export function matchDeviceAlias(states, device, term, limit = ICON_SUGGESTION_LIMIT) {
  if (!device) return [];
  const alias = "_device";
  if (term.startsWith(`${alias}.`)) {
    const typed = term.slice(alias.length + 1);
    // The facts come first: they are what the device itself says, so they are
    // offered on every page -- a hub, with no state to read an attribute from,
    // can still answer these.
    const facts = DEVICE_FACTS.filter((f) => f.startsWith(typed.toLowerCase()));
    // What the fact says, beside it. A fact the integration never filled in
    // gets no note, which is the same thing it will draw: nothing.
    const fact = (attr) => ({
      id: `${alias}.${attr}`, name: String(device.facts?.[attr] ?? ""),
    });
    if (!device.entity) return facts.slice(0, limit).map(fact);
    // The queue names are offered on a player whose queue the integration reads.
    const queue = states[deviceAttribute(device.entity, "media_title_prev").split(".").slice(0, 2).join(".")]
      ? Object.keys(DEVICE_QUEUE_ATTRIBUTES).filter((a) => a.startsWith(typed.toLowerCase()))
      : [];
    const attrs = matchAttributes(states, device.entity, typed, limit)
      // A fact is read from the device, not from the entity attribute it is
      // spelled after. It is already offered above, as the fact it is, and
      // must not appear again here as an attribute it would not be read as.
      .filter((attr) => !DEVICE_FACTS.includes(attr));
    return [
      ...facts.map(fact),
      ...[...attrs, ...queue].map((attr) => ({ id: `${alias}.${attr}`, name: "" })),
    ].slice(0, limit);
  }
  return alias.startsWith(term) ? [{ id: alias, name: device.name || device.entity || "" }] : [];
}

/**
 * *value* with the `${…` described by *query* completed to `${pick}`.
 * What is left of the word after the caret and a closing brace already there are replaced, not doubled. Returns the new text
 * and where the caret goes: just before the `}`, so `.attribute` can follow.
 */
export function applyVariablePick(value, query, pick) {
  const text = String(value ?? "");
  const isFunction = pick.endsWith("(");
  const key = query.stage === "attribute" ? `${query.entity}.${pick}` : pick;
  const calculation = query.entityStart !== undefined;
  const head = calculation ? text.slice(0, query.entityStart) : `${text.slice(0, query.start)}\${`;
  const before = head + key;
  const opened = before.slice(before.lastIndexOf("${"));
  const open = (opened.match(/\(/g) || []).length - (opened.match(/\)/g) || []).length;
  const tail = text.slice(query.end).replace(/^[A-Za-z0-9_.]*/, "");
  // In a calculation what follows the caret up to the variable's own `}`
  // (`, 2)`, ` + 1`) stays as typed; only brackets and the brace still missing
  // are supplied. Elsewhere that stretch is dropped.
  const m = /^([^{}$]*)\}/.exec(tail);
  const inside = m && (calculation || /^\s*$/.test(m[1])) ? m[1] : "";
  const rest = m && (calculation || /^\s*$/.test(m[1])) ? tail.slice(m[0].length) : tail;
  const kept = calculation ? inside : "";
  const missing = Math.max(open - (inside.match(/\)/g) || []).length, 0);
  return { value: `${before}${kept}${")".repeat(missing)}}${rest}`, caret: before.length, isFunction };
}
