"""Which pages a remote can still reach once some pages are hidden."""

from __future__ import annotations

from typing import Any

from ..action_controller.toggle import TOGGLE_KEY
from ..shared.assignment import ASSIGNMENT_LONGTOUCH_KEY
from .const import is_own_hidden, is_subpage

_GOTO_PAGE = "lizaip.goto_page"


def _target(steps: Any) -> int | None:
    if not isinstance(steps, list) or not steps or not isinstance(steps[0], dict):
        return None
    step = steps[0]
    if (step.get("action") or step.get("service")) != _GOTO_PAGE:
        return None
    try:
        return int((step.get("data") or {}).get("page_id") or 0) or None
    except (TypeError, ValueError):
        return None


def linked_page_ids(assign: Any) -> set[int]:
    """The pages a button's click, long touch, overrides and toggle rules open."""
    if not isinstance(assign, dict):
        return set()
    found = [_target(assign.get("config")), _target(assign.get(ASSIGNMENT_LONGTOUCH_KEY))]
    overrides = assign.get("overrides")
    if isinstance(overrides, dict):
        found += [_target(o.get("config")) for o in overrides.values() if isinstance(o, dict)]
    toggle = assign.get(TOGGLE_KEY)
    rules = toggle.get("rules") if isinstance(toggle, dict) else None
    if isinstance(rules, list):
        found += [_target(r.get("config")) for r in rules if isinstance(r, dict)]
    return {t for t in found if t is not None}


def hidden_via_ids(pages: list[Any], assignments: dict[Any, Any]) -> set[int]:
    """Subpages that are linked from other pages, none of which is left to open them.

    A page that is not a subpage, or is linked from nowhere, stays up to its own
    flag. The rest are reached from those pages through links that skip hidden
    pages, so a chain of subpages follows its main page and a loop cannot keep
    itself shown.
    """
    by_id = {p["id"]: p for p in pages if isinstance(p, dict) and "id" in p}
    links: dict[int, set[int]] = {}
    for pid, buttons in assignments.items():
        if pid not in by_id or not isinstance(buttons, dict):
            continue
        for assign in buttons.values():
            links.setdefault(pid, set()).update(linked_page_ids(assign))
    referred = {t for src, targets in links.items() for t in targets if t != src and t in by_id}
    reached = {
        pid for pid, page in by_id.items()
        if not is_own_hidden(page) and (not is_subpage(page) or pid not in referred)
    }
    todo = list(reached)
    while todo:
        for target in links.get(todo.pop(), ()):
            if target in by_id and target not in reached and not is_own_hidden(by_id[target]):
                reached.add(target)
                todo.append(target)
    return {pid for pid, page in by_id.items() if not is_own_hidden(page) and pid not in reached}
