"""Template token resolution against the dynamic source registry.

Token grammar (1-based index, matching how template authors count buttons)::

    @<source>[N]            whole-button shorthand
    @<source>[N].<field>    per-field substitution

``<source>`` is any registered id, so ``@favorites[1]`` and
``@scenes[3].title`` use the same mechanism. It may also name a *placeholder*
— a template-level definition pairing a source with the static fields every
button built from it shares — which expands to the same two forms before
anything else runs. Every token-bearing button also gets a ``_dynamic`` sidecar
describing how it was resolved, so stored assignments can be re-resolved later.
"""
from __future__ import annotations

import asyncio
import logging
import re
from copy import deepcopy
from typing import Any, NamedTuple, cast

from homeassistant.core import HomeAssistant

from .items import DEFAULT_MAX_ITEMS, DynamicItem, ResolveResult
from .sources import (
    async_resolve_source,
    get_source,
    spec_key,
)

_LOGGER = logging.getLogger(__name__)

#: ``@source[N]`` or ``@source[N].field``
TOKEN_RE = re.compile(r"^@([a-z][a-z0-9_]*)\[(\d+)\](?:\.(\w+))?$")

#: Template-button field → attribute of :class:`DynamicItem`.
FIELD_MAP = {
    "tooltip": "button_tooltip",
    "icon": "icon",
    "title": "title",
    "thumbnail": "icon",
    "data": "data",
    "action": "action",
}

class BindingResolution(NamedTuple):
    """What one re-resolve of a binding found."""

    item: DynamicItem | None
    error: str | None


#: Template-button field → where it lands on a stored assignment.
#: ``config`` fields address ``assignment["config"][0][...]``.
ASSIGNMENT_FIELD_MAP = {
    "tooltip": ("tooltip", None),
    "icon": ("icon", None),
    "data": ("config", "data"),
    "action": ("config", "action"),
}

#: Marker key on a resolved template button; consumed by ``generate_assignments``.
DYNAMIC_KEY = "_dynamic"

#: Top-level template key holding reusable button definitions.
PLACEHOLDERS_KEY = "placeholders"

#: Keys of a placeholder that configure it rather than land on the button.
PLACEHOLDER_META = frozenset({"source", "spec", "overflow"})

#: What the whole-button shorthand maintains, and so what a placeholder binds
#: for every field it does not state statically itself.
BOUND_FIELDS = ["tooltip", "icon", "data", "action"]


def config_step(btn_def: dict[str, Any]) -> dict[str, Any] | None:
    """The single action step of a page-shaped button, if it has one."""
    config = btn_def.get("config")
    if isinstance(config, list) and config and isinstance(config[0], dict):
        return config[0]
    return None


def _page_read(btn_def: Any, field: str) -> tuple[bool, Any]:
    """Whether the button states one runtime field, and what it says.

    :data:`ASSIGNMENT_FIELD_MAP` already says where each runtime field lands on
    a stored assignment, so reading a page-shaped button is that map run
    backwards. One lookup, so "where does this live" has a single answer.

    The runtime spelling is the fallback, and it is load-bearing: bound buttons
    carry it, and every page persists it in ``dynamic.fields`` for
    :mod:`refresh` to read back. Renaming it would be a migration of pages
    already on disk, so only the files changed.
    """
    if not isinstance(btn_def, dict):
        return False, None
    key, sub = ASSIGNMENT_FIELD_MAP.get(field, (field, None))
    if sub is None:
        holder, name = btn_def, key
    else:
        holder, name = config_step(btn_def) or {}, sub
    if name in holder:
        return True, holder[name]
    if field in btn_def:
        return True, btn_def[field]
    return False, None


def page_states(btn_def: Any, field: str) -> bool:
    """Whether the button says *field* at all, in either spelling.

    Presence, not truth: ``action: null`` says the button does nothing, which
    is a statement; an absent key is what a placeholder fills with a token.
    """
    stated, _ = _page_read(btn_def, field)
    return stated


def page_field(btn_def: Any, field: str) -> Any:
    """Read one runtime field off a button written in the page format."""
    _, value = _page_read(btn_def, field)
    return value


def page_target_entity(btn_def: dict[str, Any]) -> Any:
    """The entity a button pins itself to, or ``None`` to derive one.

    A page names the subject in its step's ``target``; a preset writes
    :data:`TARGET_TOKEN` there for "the bound target", which is what deriving
    produces anyway — so the token reads as absence, not as an unmatchable id.
    """
    step = config_step(btn_def)
    target = step.get("target") if step else None
    if isinstance(target, dict):
        declared = target.get("entity_id")
        if isinstance(declared, str):
            declared = declared.strip()
            return None if declared in ("", TARGET_TOKEN) else declared
    return None


def page_slider(btn_def: dict[str, Any]) -> dict[str, Any]:
    """The block a slider's mechanics are declared in.

    A page keeps them under ``slider_actions``; nothing else on the button is
    a slider's to read.
    """
    block = btn_def.get("slider_actions")
    return block if isinstance(block, dict) else {}


def expand_placeholders(template: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Rewrite ``@<placeholder>[N]`` buttons into ordinary token entries.

    A placeholder names a source and the static fields every button built from
    it shares, so twelve Hue lamps read as twelve ``@mylight[N]`` lines instead
    of twelve copies of the same three static keys. Whatever the placeholder
    states statically it owns; every remaining field is bound to the source, so
    a static value and a bound one can never contradict each other.

    Expansion happens before scanning/resolution, so ``scan_requirements``, the
    ``_dynamic`` sidecar and ``generate_assignments`` see only ordinary tokens.
    Returns overflow fallbacks keyed by slot.
    """
    buttons = template.get("buttons")
    placeholders = template.get(PLACEHOLDERS_KEY)
    if not isinstance(buttons, dict) or not isinstance(placeholders, dict):
        return {}

    overflow_defs: dict[str, dict[str, Any]] = {}
    expanded: dict[str, Any] = {}
    used: set[str] = set()

    for btn_key, val in buttons.items():
        parsed = parse_token(val)
        spec = placeholders.get(parsed[0]) if parsed else None
        # Only the whole-button form takes a placeholder: a per-field token
        # already says which field it fills, leaving nothing to expand.
        if not parsed or parsed[2] is not None or not isinstance(spec, dict):
            expanded[btn_key] = val
            continue

        used.add(parsed[0])
        source_id = str(spec.get("source") or "").strip()
        if not TOKEN_RE.match(f"@{source_id}[1]"):
            _LOGGER.warning(
                "placeholder %r: %r is not a valid source id; leaving %s as written",
                parsed[0], spec.get("source"), btn_key,
            )
            expanded[btn_key] = val
            continue

        index = parsed[1] + 1
        statics = {k: v for k, v in spec.items() if k not in PLACEHOLDER_META}
        if statics:
            expanded[btn_key] = {
                **statics,
                **{
                    field: f"@{source_id}[{index}].{field}"
                    for field in BOUND_FIELDS
                    if not page_states(statics, field)
                },
            }
        else:
            # Nothing template-owned to add: the plain shorthand already says it.
            expanded[btn_key] = f"@{source_id}[{index}]"

        overflow = spec.get("overflow")
        if overflow is not None and not isinstance(overflow, dict):
            _LOGGER.warning(
                "placeholder %r: 'overflow' must be a mapping, got %r",
                parsed[0], overflow,
            )
        elif overflow is not None:
            overflow_defs[btn_key] = dict(overflow)

    buttons.clear()
    buttons.update(expanded)
    _keep_used_placeholders(template, placeholders, used)
    return overflow_defs


def _keep_used_placeholders(template: dict[str, Any], placeholders: dict[str, Any], used: set[str]) -> None:
    """Drop the placeholders this page does not use that share a source with
    one it does.

    A template's placeholders serve all its pages, and two of them may narrow
    one source differently -- a TV's apps on one page, its inputs on another.
    A page fetches a source once, so the spec it fetches with must be the one
    its own buttons named. Writes a new mapping: pages may share the old one.
    """
    if not used:
        return

    def source_of(spec: Any) -> str:
        return str(spec.get("source") or "").strip() if isinstance(spec, dict) else ""

    used_sources = {source_of(placeholders[name]) for name in used}
    template[PLACEHOLDERS_KEY] = {
        name: spec for name, spec in placeholders.items()
        if name in used or source_of(spec) not in used_sources
    }


def _apply_overflow(buttons: dict[str, Any], overflow_defs: dict[str, dict[str, Any]]) -> None:
    """Give past-the-end slots their static fallback, keeping the binding.

    Overflow slots are still bound, only currently empty, so later refreshes can
    fill them when the source grows. Only display fields are replaced.
    """
    for btn_key, overflow in overflow_defs.items():
        button = buttons.get(btn_key)
        if not isinstance(button, dict):
            continue
        binding = button.get(DYNAMIC_KEY)
        if not isinstance(binding, dict) or not binding.get("stale"):
            continue
        # Only placeholders are overflow. Soft source failures keep last-known
        # content; initial unreadable sources still take fallback icons while
        # their bindings survive for later refill.
        if button.get("tooltip") != "" or button.get("action") != "null":
            continue
        for field, value in overflow.items():
            if field != DYNAMIC_KEY:
                button[field] = value


def parse_token(value: Any) -> tuple[str, int, str | None] | None:
    """Return ``(source_id, index, field)`` for a token string, else ``None``.

    ``index`` is returned 0-based; ``field`` is ``None`` for the whole-button
    shorthand.
    """
    if not isinstance(value, str):
        return None
    match = TOKEN_RE.match(value.strip())
    if not match:
        return None
    source_id, raw_index, field = match.groups()
    return source_id, int(raw_index) - 1, field


def button_tokens(btn_def: Any) -> dict[str, tuple[str, int, str | None]]:
    """Map each token-bearing field of a button to its parsed token.

    The whole-button shorthand is reported under the empty-string key so the
    two forms can be handled by one caller.
    """
    if isinstance(btn_def, str):
        parsed = parse_token(btn_def)
        return {"": parsed} if parsed and parsed[2] is None else {}
    if not isinstance(btn_def, dict):
        return {}
    found: dict[str, tuple[str, int, str | None]] = {}
    for field, val in btn_def.items():
        parsed = parse_token(val)
        if parsed and parsed[2] is not None:
            found[field] = parsed
    return found


def _binding_owner(
    tokens: dict[str, tuple[str, int, str | None]],
) -> tuple[str, int, list[str]]:
    """``(source, index, fields)``: the item a button's binding names, and
    which of its fields that binding maintains.

    The whole-button shorthand binds :data:`BOUND_FIELDS`. Otherwise the first
    token in author order owns the binding, so adding or renaming fields does
    not move ownership; fields bound to a *different* item are substituted once
    and never refreshed, so they are not part of this binding either.
    *tokens* is :func:`button_tokens`' answer, never empty.
    """
    if "" in tokens:
        source_id, index, _ = tokens[""]
        return source_id, index, list(BOUND_FIELDS)
    source_id, index, _ = next(iter(tokens.values()))
    return source_id, index, [
        field for field, (src, idx, _f) in tokens.items()
        if (src, idx) == (source_id, index)
    ]


def scan_requirements(buttons: dict[str, Any]) -> dict[str, int]:
    """Highest 1-based index each source needs across *buttons*.

    One entry per source means one fetch per page, not one browse per button on
    a Sonos favorites page.
    """
    needed: dict[str, int] = {}
    for btn_def in (buttons or {}).values():
        for _field, (source_id, idx, _f) in button_tokens(btn_def).items():
            needed[source_id] = max(needed.get(source_id, 0), idx + 1)
    return needed


def substitute_target(value: Any, target_entity: str) -> Any:
    """Replace ``@target`` throughout *value* (recurses into dicts/lists)."""
    return substitute_tokens(value, {TARGET_TOKEN: target_entity})


#: The entity the page is bound to. Only meaningful for a device-mode template.
TARGET_TOKEN = "@target"

#: The config entry the page is bound to, for a template whose ``target_selector``
#: names a ``config_entry`` rather than a device — a Hue *bridge*, say, whose
#: lights the page is filled from. Only valid inside a placeholder's ``spec:``,
#: which is the one place that is resolved with the entry in hand.
TARGET_ENTRY_TOKEN = "@target_entry"


def substitute_tokens(value: Any, replacements: dict[str, str]) -> Any:
    """Replace every token in *replacements* throughout *value*.

    Recurses into dicts and lists. Longer tokens are substituted first, which is
    not a micro-optimisation but the whole reason this takes a mapping at all:
    ``@target`` is a prefix of ``@target_entry``, so replacing it first would
    turn ``@target_entry`` into ``light.kitchen_entry``.
    """
    if isinstance(value, str):
        for token in sorted(replacements, key=len, reverse=True):
            value = value.replace(token, replacements[token])
        return value
    if isinstance(value, dict):
        return {k: substitute_tokens(v, replacements) for k, v in value.items()}
    if isinstance(value, list):
        return [substitute_tokens(v, replacements) for v in value]
    return value


def _placeholder_spec(template: dict[str, Any], source_id: str) -> Any:
    """The ``spec:`` declared by the placeholder bound to *source_id*, if any.

    A source is fetched once per page, so two placeholders that narrow the same
    source differently cannot both be honoured — the first is used and the
    disagreement logged, rather than silently fetching one and binding the other.
    """
    found: Any = None
    for name, spec in (template.get(PLACEHOLDERS_KEY) or {}).items():
        if not isinstance(spec, dict):
            continue
        if str(spec.get("source") or "").strip() != source_id:
            continue
        declared = spec.get("spec")
        if declared is None:
            continue
        if found is None:
            found = declared
        elif declared != found:
            _LOGGER.warning(
                "placeholder %r narrows source %r differently from an earlier "
                "placeholder; keeping %r", name, source_id, found,
            )
    return found


def spec_for_source(
    template: dict[str, Any],
    source_id: str,
    target_entity: str,
    domain_entities: dict[str, str] | None = None,
    target_config_entry: str = "",
    remote_entry: str = "",
) -> dict[str, Any]:
    """Build the spec a template wants for *source_id*.

    A placeholder may narrow its source with ``spec:``; a string value is
    shorthand for ``{entity: ...}``. Missing ``entity`` falls back to the page
    target. ``@target_entry`` is valid only here because config-entry-mode
    templates name an integration instance, not a target entity; ``@remote_entry``
    names the remote the page is for (the ``pages`` source lists its pages).
    """
    return normalize_spec(
        _placeholder_spec(template, source_id), source_id, target_entity,
        domain_entities, target_config_entry, remote_entry,
    )


def normalize_spec(
    raw: Any,
    source_id: str,
    target_entity: str,
    domain_entities: dict[str, str] | None = None,
    target_config_entry: str = "",
    remote_entry: str = "",
) -> dict[str, Any]:
    """A placeholder's declared ``spec:`` as its source reads it.

    Shared by the page's sources (:func:`spec_for_source`) and the inline
    tokens, so both accept the same shorthand and fill the same defaults.
    """
    if isinstance(raw, str):
        raw = {"entity": raw}
    spec = dict(raw) if isinstance(raw, dict) else {}
    replacements = {TARGET_TOKEN: target_entity, TARGET_ENTRY_TOKEN: target_config_entry}
    if remote_entry:
        replacements[REMOTE_ENTRY_TOKEN] = remote_entry
    # The tokens are swapped in place of strings, so a dict comes back a dict.
    spec = cast(dict[str, Any], substitute_tokens(spec, replacements))

    source = get_source(source_id)
    if source is not None and "entity" in (source.param_schema or {}):
        if not spec.get("entity"):
            # Prefer a sibling of the required domain; a device-mode primary
            # entity may be a non-browsable ``remote.*``.
            sibling = ""
            if source.entity_domain:
                sibling = (domain_entities or {}).get(source.entity_domain, "")
            spec["entity"] = sibling or target_entity
    return spec


def field_value(item: DynamicItem, field: str) -> Any:
    """Value of a template-button field, or ``None`` if unmapped.

    Initial resolution reads the token suffix; refresh reads ``field_map`` and
    falls back to the key. That keeps cross-mapped tokens stable.
    """
    attr = FIELD_MAP.get(field)
    if attr is None:
        return None
    value = getattr(item, attr, None)
    return dict(value) if isinstance(value, dict) else value


def _binding(
    source_id: str,
    index: int,
    spec: dict[str, Any],
    target_entity: str,
    fields: list[str],
    item: DynamicItem | None,
    *,
    stale: bool,
    error: str | None = None,
    field_map: dict[str, str] | None = None,
) -> dict[str, Any]:
    """The ``dynamic`` block stored beside the resolved snapshot."""
    binding: dict[str, Any] = {
        "source": source_id,
        "spec": dict(spec),
        "index": index + 1,  # stored 1-based, matching the token
        "fields": sorted(fields),
        "target_entity": target_entity,
        "identity": (item.identity or item.title) if item else "",
        "stale": bool(stale),
    }
    # Needed only for cross-mapped tokens such as
    # ``tooltip: "@favorites[1].icon"``; default bindings keep their current shape.
    trimmed = {k: v for k, v in (field_map or {}).items() if v and v != k}
    if trimmed:
        binding["field_map"] = trimmed
    if error:
        binding["error"] = error
    return binding


#: ``{@<placeholder>[N].<field>}`` inside a longer string: one value from a
#: placeholder's source, written into text once when the page is made.
INLINE_TOKEN_RE = re.compile(r"\{@([a-z][a-z0-9_]*)\[(\d+)\]\.(\w+)\}")

#: What an inline token may ask for, beyond :data:`FIELD_MAP`.
INLINE_FIELDS = {"entity_id": "identity"}


def _inline_names(value: Any, found: dict[str, int]) -> None:
    """Record the highest index each placeholder is asked for inside *value*."""
    if isinstance(value, str):
        for name, idx, _field in INLINE_TOKEN_RE.findall(value):
            found[name] = max(found.get(name, 0), int(idx))
    elif isinstance(value, dict):
        for v in value.values():
            _inline_names(v, found)
    elif isinstance(value, list):
        for v in value:
            _inline_names(v, found)


def _inline_fill(value: Any, items: dict[str, list[DynamicItem]], missing: list[str]) -> Any:
    """*value* with every inline token written out; misses go to *missing*."""
    if isinstance(value, str):
        def _sub(match: re.Match[str]) -> str:
            name, idx, field = match.group(1), int(match.group(2)), match.group(3)
            found = items.get(name) or []
            item = found[idx - 1] if 0 < idx <= len(found) else None
            attr = INLINE_FIELDS.get(field) or FIELD_MAP.get(field)
            text = getattr(item, attr, None) if item is not None and attr else None
            if not isinstance(text, str) or not text:
                missing.append(match.group(0))
                return ""
            return text
        return INLINE_TOKEN_RE.sub(_sub, value)
    if isinstance(value, dict):
        return {k: _inline_fill(v, items, missing) for k, v in value.items()}
    if isinstance(value, list):
        return [_inline_fill(v, items, missing) for v in value]
    return value


#: The remote the page is being made for, by its config entry. Valid in an
#: inline placeholder's ``spec:``, so a page can read the remote's own battery.
REMOTE_ENTRY_TOKEN = "@remote_entry"


async def _async_resolve_all(
    hass: HomeAssistant, asks: list[tuple[str, dict[str, Any], int]],
) -> list[ResolveResult]:
    """``async_resolve_source`` for each ``(source, spec, max_items)``, concurrently.

    Answers come back in the order asked; a question asked twice is read once.
    """
    distinct: dict[tuple[str, str, int], tuple[str, dict[str, Any], int]] = {}
    for source_id, spec, max_items in asks:
        distinct.setdefault((source_id, spec_key(source_id, spec), max_items), (source_id, spec, max_items))
    answers = await asyncio.gather(*(
        async_resolve_source(hass, source_id, spec, max_items=max_items)
        for source_id, spec, max_items in distinct.values()
    ))
    by_key = dict(zip(distinct, answers, strict=True))
    return [by_key[(s, spec_key(s, spec), m)] for s, spec, m in asks]


async def resolve_inline_tokens(
    hass: HomeAssistant,
    template: dict[str, Any],
    target_entity: str = "",
    target_config_entry: str = "",
    remote_entry: str = "",
    domain_entities: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Write ``{@<placeholder>[N].<field>}`` out across a template's buttons.

    Lets a tile name something the template cannot know in advance -- "the first
    battery sensor" -- inside a value of its own: ``history:{@battery[1].entity_id}``
    or ``${{@battery[1].entity_id}}``. Each placeholder is resolved with its own
    ``spec``, so one page can look up a battery and a thermometer from the same
    source. Filled in once, when the page is made: entity ids do not drift, and
    the tile is an ordinary value from then on, bound to nothing.

    A button whose token finds nothing is left empty -- half a value
    (``history:?hours=24``) would draw a broken tile.
    """
    buttons = template.get("buttons")
    placeholders = template.get(PLACEHOLDERS_KEY) or {}
    if not isinstance(buttons, dict):
        return template
    wanted: dict[str, int] = {}
    _inline_names(buttons, wanted)
    _inline_names(template.get("title"), wanted)
    if not wanted:
        return template

    items: dict[str, list[DynamicItem]] = {}
    asks: dict[str, tuple[str, dict[str, Any], int]] = {}
    for name, max_index in wanted.items():
        ph = placeholders.get(name)
        source_id = str((ph or {}).get("source") or "").strip() if isinstance(ph, dict) else ""
        if not source_id or not isinstance(ph, dict):
            _LOGGER.warning("inline token names %r, which is no placeholder with a source", name)
            items[name] = []
            continue
        spec = normalize_spec(
            ph.get("spec"), source_id, target_entity,
            domain_entities, target_config_entry, remote_entry,
        )
        asks[name] = (source_id, spec, max(max_index, DEFAULT_MAX_ITEMS))
    # The sources are read side by side: each may be a speaker on the network.
    results = await _async_resolve_all(hass, list(asks.values()))
    for name, result in zip(asks, results, strict=True):
        items[name] = list(result.items)

    for key in list(buttons):
        missing: list[str] = []
        filled = _inline_fill(buttons[key], items, missing)
        if missing:
            _LOGGER.debug("Template button %s left empty: nothing for %s", key, missing)
            del buttons[key]
        else:
            buttons[key] = filled
    if "title" in template:
        missing = []
        title = _inline_fill(template["title"], items, missing)
        template["title"] = "" if missing else title
    return template


def _resolve_whole_button(
    resolved: dict[str, tuple[list[DynamicItem], str | None]],
    specs: dict[str, dict[str, Any]],
    target_entity: str,
    bound_source: str,
    bound_index: int,
    owned_fields: list[str],
) -> dict[str, Any]:
    """Resolve a whole-button token (``@source[N]``)."""
    items, error = resolved.get(bound_source, ([], "unresolved"))
    item = items[bound_index] if 0 <= bound_index < len(items) else None
    if item is not None:
        return {
            "tooltip": item.button_tooltip,
            "icon": item.icon,
            "action": item.action,
            "data": dict(item.data),
            DYNAMIC_KEY: _binding(
                bound_source, bound_index, specs.get(bound_source, {}), target_entity,
                owned_fields, item, stale=bool(error), error=error,
            ),
        }
    return {
        "tooltip": "",
        "action": "null",
        DYNAMIC_KEY: _binding(
            bound_source, bound_index, specs.get(bound_source, {}), target_entity,
            owned_fields, None, stale=True,
            error=error or "index out of range",
        ),
    }


def _resolve_field_button(
    btn_key: str,
    btn_def: dict[str, Any],
    tokens: dict[str, tuple[str, int, str | None]],
    resolved: dict[str, tuple[list[DynamicItem], str | None]],
    specs: dict[str, dict[str, Any]],
    target_entity: str,
    bound_source: str,
    bound_index: int,
    owned_fields: list[str],
) -> dict[str, Any]:
    """Resolve per-field dynamic tokens on a button dict."""
    out: dict[str, Any] = {}
    bound_fields: list[str] = []
    bound_item: DynamicItem | None = None
    if len(owned_fields) != len(tokens):
        # Mixed-item fields are substituted once but left out of refresh;
        # one bound item must not overwrite fields from another.
        _LOGGER.warning(
            "Template button %r mixes dynamic items (%s); binding to %s[%d] "
            "and leaving %s static",
            btn_key,
            sorted({f"@{s}[{i + 1}]" for s, i, _f in tokens.values()}),
            bound_source, bound_index + 1,
            sorted(set(tokens) - set(owned_fields)),
        )
    missing = False
    error_text: str | None = None

    for field, val in btn_def.items():
        token = tokens.get(field)
        if token is None:
            out[field] = val
            continue
        source_id, idx, token_field = token
        items, error = resolved.get(source_id, ([], "unresolved"))
        item = items[idx] if 0 <= idx < len(items) else None
        if error:
            error_text = error
        if item is None:
            missing = True
            error_text = error_text or "index out of range"
            continue
        value = field_value(item, token_field or "")
        if value is None:
            missing = True
            error_text = error_text or f"unknown field '{token_field}'"
            continue
        out[field] = value
        if field in owned_fields:
            bound_item = item
            bound_fields.append(field)

    binding = _binding(
        bound_source, bound_index, specs.get(bound_source, {}), target_entity,
        bound_fields or owned_fields, bound_item,
        stale=missing or bool(error_text), error=error_text,
        field_map={
            f: (tokens[f][2] or "")
            for f in (bound_fields or owned_fields)
            if f in tokens
        },
    )

    if missing:
        # Static fields survive missing items so a later refill still has
        # the template-owned action/slider context.
        statics = {k: v for k, v in btn_def.items() if k not in tokens}
        return {
            **statics,
            "tooltip": "",
            "action": statics.get("action") or "null",
            DYNAMIC_KEY: binding,
        }
    out[DYNAMIC_KEY] = binding
    return out


async def resolve_template_variables(
    hass: HomeAssistant,
    template: dict[str, Any],
    target_entity: str,
    domain_entities: dict[str, str] | None = None,
    target_config_entry: str = "",
    remote_entry: str = "",
) -> dict[str, Any]:
    """Resolve all ``@<source>[N]`` tokens in a template's buttons.

    Mutates and returns *template*. Missing items become blank buttons with a
    kept ``_dynamic`` binding so a later refresh can refill them.
    ``target_config_entry`` reaches source specs as ``@target_entry``, and
    ``remote_entry`` -- the remote the page is for -- reaches inline
    placeholders' specs as ``@remote_entry``.
    """
    await resolve_inline_tokens(
        hass, template, target_entity, target_config_entry, remote_entry,
        domain_entities,
    )
    buttons = template.get("buttons") or {}
    overflow_defs = expand_placeholders(template)
    needed = scan_requirements(buttons)
    if not needed:
        return template

    resolved: dict[str, tuple[list[DynamicItem], str | None]] = {}
    specs: dict[str, dict[str, Any]] = {}

    for source_id in needed:
        spec = spec_for_source(
            template, source_id, target_entity, domain_entities, target_config_entry,
            remote_entry,
        )
        specs[source_id] = spec
    results = await _async_resolve_all(hass, [
        (source_id, specs[source_id], max(max_index, DEFAULT_MAX_ITEMS))
        for source_id, max_index in needed.items()
    ])
    for source_id, result in zip(needed, results, strict=True):
        resolved[source_id] = (result.items, result.error)
        _LOGGER.debug(
            "Resolved %d items from %r for %s%s",
            len(result.items), source_id, target_entity,
            f" (error: {result.error})" if result.error else "",
        )

    for btn_key in list(buttons.keys()):
        btn_def = buttons[btn_key]
        tokens = button_tokens(btn_def)
        if not tokens:
            continue

        bound_source, bound_index, owned_fields = _binding_owner(tokens)
        if "" in tokens:
            buttons[btn_key] = _resolve_whole_button(
                resolved, specs, target_entity, bound_source, bound_index, owned_fields,
            )
            continue

        if not isinstance(btn_def, dict):
            continue

        buttons[btn_key] = _resolve_field_button(
            btn_key, btn_def, tokens, resolved, specs, target_entity,
            bound_source, bound_index, owned_fields,
        )

    _apply_overflow(buttons, overflow_defs)
    return template


# ``source``, ``spec``, ``index``, ``fields`` and ``target_entity`` are binding
# keys a template already states, and so need not be stored beside each
# generated button. Everything outside them — the resolved item, whether it is
# stale, why — is what a refresh actually found, and only disk knows it.


def template_bindings(
    template: dict[str, Any],
    target_entity: str,
    target_config_entry: str = "",
    domain_entities: dict[str, str] | None = None,
) -> dict[str, dict[str, Any]]:
    """What each bound button's binding would be, read back off the template.

    A generated page stored its source, spec and tracked-field list beside every
    button, then again at page level once those were hoisted — all of it a
    transcript of what ``@lamp[3]`` in the template already says. This recovers
    that half from the template, so a page file can carry only what a refresh
    discovered.

    Derivation is deliberately registry-free, unlike page creation, which can
    fall back to a sibling entity of the target's device. A template that needs
    that fallback will derive a spec differing from the stored one; the caller
    compares before dropping anything, so such a page simply keeps its spec on
    disk instead of being quietly given the wrong one. No shipped template does
    this today, which is exactly why it would otherwise go unnoticed.

    *domain_entities* (the target device's entities by domain) opts into that
    fallback, for a caller that is about to resolve the binding live.

    *template* is not mutated.
    """
    template = deepcopy(template)
    buttons = template.get("buttons")
    if not isinstance(buttons, dict):
        return {}
    expand_placeholders(template)

    specs: dict[str, dict[str, Any]] = {}
    derived: dict[str, dict[str, Any]] = {}

    for btn_key, btn_def in buttons.items():
        tokens = button_tokens(btn_def)
        if not tokens:
            continue
        source_id, index, fields = _binding_owner(tokens)
        if source_id not in specs:
            specs[source_id] = spec_for_source(
                template, source_id, target_entity, domain_entities, target_config_entry,
            )
        derived[btn_key] = {
            "source": source_id,
            "spec": deepcopy(specs[source_id]),
            "index": index + 1,  # stored 1-based, matching the token
            "fields": sorted(fields),
            "target_entity": target_entity,
        }
    return derived


async def resolve_binding(
    hass: HomeAssistant,
    binding: dict[str, Any],
    *,
    cache: dict[Any, Any] | None = None,
) -> BindingResolution:
    """Re-resolve one stored ``dynamic`` binding.

    ``item is None`` means the index no longer exists; ``error`` means the
    source could not be read. Removed favorites should blank buttons;
    unreachable speakers should keep last-known content. Empty source answers
    are successful resolves, not errors.

    ``cache`` lets a caller refreshing many bindings at once resolve each
    distinct source only once. A page is normally bound to one or two sources
    across all of its buttons, and reading a source can mean talking to a
    speaker over the network, so without it a refresh asked the same question
    once per button. Pass a dict that lives no longer than the refresh: this
    deliberately has no expiry, because its whole purpose is to make one
    refresh self-consistent, not to remember anything afterwards.
    """
    source_id = binding.get("source") or ""
    index = int(binding.get("index") or 0) - 1
    spec = binding.get("spec")
    if not isinstance(spec, dict):
        spec = {}
    if not source_id or index < 0:
        return BindingResolution(None, "invalid binding")

    max_items = max(index + 1, DEFAULT_MAX_ITEMS)
    result = await async_cached_resolve(hass, source_id, spec, max_items, cache)
    item = result.items[index] if index < len(result.items) else None
    return BindingResolution(item, result.error)


async def async_cached_resolve(
    hass: HomeAssistant,
    source_id: str,
    spec: dict[str, Any],
    max_items: int,
    cache: dict[Any, Any] | None,
) -> ResolveResult:
    """`async_resolve_source`, answered from *cache* when it already knows.

    The same question is answered once. A read for a different *max_items*
    stands in only when it was not cut short: fewer items than either read
    asks for is every item there is, so the other read would give the same
    list. A read that was cut short is not reused for another length -- a
    source may order what it kept (a TV's inputs), so a wider read is not
    always the narrower one plus more.
    """
    if cache is None:
        return await async_resolve_source(hass, source_id, spec, max_items=max_items)
    skey = spec_key(source_id, spec)
    key = (source_id, skey, max_items)
    result = cache.get(key)
    if result is None:
        result = next(
            (
                r for (src, k, fetched), r in cache.items()
                if src == source_id and k == skey and not r.error
                and len(r.items) < min(fetched, max_items)
            ),
            None,
        )
    if result is None:
        result = await async_resolve_source(hass, source_id, spec, max_items=max_items)
    cache[key] = result
    return result
