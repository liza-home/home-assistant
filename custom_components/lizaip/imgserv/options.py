"""Query-string option parsing for the lizaIP Image Server."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any, cast

from homeassistant.util import dt as dt_util

from ..shared import theme as theme_registry
from .const import (
    COLOR_NAMES,
    DEFAULT_BG_COLOR,
    DEFAULT_FG_COLOR,
    DEFAULT_SIZE,
    MAX_SIZE,
    MODE_DEFAULTS,
    SIZE_IDS,
    gradient_stops,
    parse_color,
)
from .render_history import DEFAULT_HOURS, MAX_DAYS, MAX_HOURS

# Lowercase spellings that disable boolean query flags (?crop=, ?alpha=).
_FALSE_VALUES = ("0", "false", "no")


class _ImgservError(Exception):
    """HTTP error raised by option parsers and source handlers."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def _parse_size(size_str: str | None) -> tuple[int, int]:
    """Parse '64', '100x200', or symbolic IDs like 'tile'. Returns (w, h)."""
    if not size_str:
        return DEFAULT_SIZE
    size_str = size_str.strip()
    named = SIZE_IDS.get(size_str.lower())
    if named:
        return named[:2]
    try:
        if "x" in size_str:
            w, h = (int(p) for p in size_str.split("x", 1))
        else:
            w = h = int(size_str)
    except ValueError:
        return DEFAULT_SIZE
    return (max(1, min(w, MAX_SIZE)), max(1, min(h, MAX_SIZE)))


def _parse_box(raw: str | None) -> tuple[int, int, int, int] | None:
    """Parse ``x,y,w,h`` crop rectangle applied after sizing."""
    if not raw or not raw.strip():
        return None
    parts = raw.strip().split(",")
    if len(parts) != 4:
        raise ValueError("box takes four numbers: x,y,w,h")
    try:
        x, y, w, h = (int(p) for p in parts)
    except ValueError:
        raise ValueError("box takes whole numbers: x,y,w,h") from None
    if x < 0 or y < 0:
        raise ValueError("box starts at 0,0 or further in, never before it")
    if w < 1 or h < 1:
        raise ValueError("box needs a width and a height of at least 1")
    return (x, y, min(w, MAX_SIZE), min(h, MAX_SIZE))


def _parse_font_size(raw: str | None) -> int | None:
    """Parse an optional integer font_size query param."""
    if not raw:
        return None
    try:
        size = int(raw)
    except (ValueError, TypeError):
        return None
    return size if 0 < size <= MAX_SIZE else None


def _default_font_size(size_str: str | None) -> int | None:
    """Font size named by a symbolic ``size``, or ``None``."""
    named = SIZE_IDS.get((size_str or "").strip().lower())
    return named.font_size if named else None


def _parse_radius(raw: str | None) -> int | None:
    """Parse optional corner radius (0..100 %); invalid leaves the default."""
    if raw is None or not raw.strip().isdigit():
        return None
    return min(int(raw), 100)


def _parse_int_range(raw: str, name: str, lo: int, hi: int) -> int:
    """Parse an integer query value bounded to ``[lo, hi]``."""
    try:
        value = int(raw)
    except (ValueError, TypeError) as err:
        raise ValueError(f"{name} must be an integer") from err
    if not lo <= value <= hi:
        raise ValueError(f"{name} must be between {lo} and {hi}")
    return value


def _parse_percent(raw: str | None) -> int | None:
    """Parse optional fill percentage query (0..100)."""
    if raw is None or raw.strip() == "":
        return None
    return _parse_int_range(raw, "percent", 0, 100)


def _parse_span(query: Mapping[str, str]) -> timedelta:
    """Parse ``hours`` or ``days`` (mutually exclusive) for a ``history:`` graph."""
    hours_raw, days_raw = query.get("hours"), query.get("days")
    has_hours = hours_raw is not None and hours_raw.strip() != ""
    has_days = days_raw is not None and days_raw.strip() != ""
    if has_hours and has_days:
        raise ValueError("use hours or days, not both")
    if has_days:
        return timedelta(days=_parse_int_range(cast(str, days_raw), "days", 1, MAX_DAYS))
    if has_hours:
        return timedelta(hours=_parse_int_range(cast(str, hours_raw), "hours", 1, MAX_HOURS))
    return timedelta(hours=DEFAULT_HOURS)


def _parse_time(raw: str | None, name: str) -> datetime | None:
    """Parse an absolute ``start_time``/``end_time`` into UTC, or ``None``."""
    if raw is None or raw.strip() == "":
        return None
    parsed = dt_util.parse_datetime(raw.strip())
    if parsed is None:
        raise ValueError(f"{name} must be a date and time (e.g. 2026-10-10T08:00:00Z)")
    return dt_util.as_utc(parsed)


def _parse_period(query: Mapping[str, str]) -> tuple[datetime, datetime]:
    """Resolve ``(start, end)`` UTC window for a ``history:`` graph."""
    span = _parse_span(query)
    start = _parse_time(query.get("start_time"), "start_time")
    end = _parse_time(query.get("end_time"), "end_time")

    if end is None:
        end = dt_util.utcnow()
    if start is None:
        start = end - span

    if end <= start:
        raise ValueError("end_time must be after start_time")
    if end - start > timedelta(hours=MAX_HOURS):
        raise ValueError(f"the period must not be longer than {MAX_HOURS} hours")
    return start, end


def _parse_flag(raw: str | None, default: bool) -> bool:
    """Parse a boolean query flag. Absent or empty means *default*."""
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() not in _FALSE_VALUES


def _first_param(query: Mapping[str, str], *names: str) -> str | None:
    """First non-empty value among *names*, in query-string order."""
    for key, value in query.items():
        if key in names and value:
            return value
    return None


def _resolve_colors(
    mode: str,
    fg_raw: str | None,
    bg_raw: str | None,
    theme: theme_registry.Theme | None = None,
) -> tuple[tuple[Any, ...], tuple[Any, ...]]:
    """Resolve fg/bg RGBA tuples from mode, explicit params, and optional theme."""
    # Only ``light`` names a colour of its own; ``dark`` and no mode use the theme's.
    names = theme.colors if theme is not None else COLOR_NAMES
    mode_fg, default_bg = MODE_DEFAULTS.get(mode, (DEFAULT_FG_COLOR, DEFAULT_BG_COLOR))
    fallback_fg = (
        parse_color("black", names) or mode_fg if mode == "light"
        else (theme.color("default") or mode_fg if theme is not None else mode_fg)
    )
    fg = parse_color(fg_raw, names) or fallback_fg
    bg = parse_color(bg_raw, names) or default_bg
    return fg, bg


def _fade(
    first: tuple[Any, ...], stops: tuple[str, ...], theme: theme_registry.Theme,
) -> tuple[tuple[Any, ...], ...] | None:
    """Resolve gradient *stops* (with *first* already parsed), or ``None`` if invalid."""
    rest = [parse_color(s, theme.colors) for s in stops[1:]]
    return (first, *cast(list[tuple[Any, ...]], rest)) if rest and all(rest) else None


def _parse_fit(raw: str | None) -> str:
    if not raw:
        return "contain"
    fit = raw.strip().lower()
    if fit not in ("contain", "fill"):
        raise _ImgservError(400, "fit must be contain or fill")
    return fit


@dataclass(frozen=True)
class _Options:
    """Parsed query-string options shared by every source handler."""

    width: int
    height: int
    box: tuple[int, int, int, int] | None
    fg: tuple[Any, ...]
    bg: tuple[Any, ...]
    crop: bool
    keep_alpha: bool
    percent: int | None
    font_id: str | None
    font_size: int | None
    mode: str
    explicit_fg: bool
    explicit_font_size: bool
    period: tuple[datetime, datetime]
    fit: str = "contain"
    emoji: str | None = None
    radius: int | None = None
    fg_fade: tuple[tuple[Any, ...], ...] | None = None
    bg_fade: tuple[tuple[Any, ...], ...] | None = None

    @classmethod
    def from_query(cls, query: Mapping[str, str]) -> _Options:
        """Parse a query mapping. Raises ``_ImgservError`` (400) on bad input."""
        mode = query.get("mode", "").lower()
        theme = theme_registry.get_theme(query.get("theme"))
        fg_stops = gradient_stops(_first_param(query, "fg", "color"))
        bg_stops = gradient_stops(_first_param(query, "bg"))
        fg, bg = _resolve_colors(
            mode, fg_stops[0] if fg_stops else None, bg_stops[0] if bg_stops else None, theme,
        )
        font_size = _parse_font_size(query.get("font_size"))

        try:
            percent = _parse_percent(query.get("percent"))
            period = _parse_period(query)
            box = _parse_box(query.get("box"))
        except ValueError as err:
            raise _ImgservError(400, str(err)) from err

        width, height = _parse_size(query.get("size"))
        return cls(
            width=width,
            height=height,
            box=box,
            fg=fg,
            bg=bg,
            crop=_parse_flag(query.get("crop"), True),
            keep_alpha=_parse_flag(query.get("alpha"), False),
            percent=percent,
            font_id=query.get("font", "").lower() or None,
            font_size=font_size or _default_font_size(query.get("size")),
            mode=mode,
            explicit_fg=bool(fg_stops),
            explicit_font_size=font_size is not None,
            period=period,
            fit=_parse_fit(query.get("fit")),
            emoji=query.get("emoji", "").strip().lower() or None,
            radius=_parse_radius(query.get("radius")),
            fg_fade=_fade(fg, fg_stops, theme),
            bg_fade=_fade(bg, bg_stops, theme) if bg[3] else None,
        )

    def untinted(self) -> _Options:
        """Return a copy without colour/mode overrides (for logos beside tinted text)."""
        return replace(self, explicit_fg=False, mode="")
