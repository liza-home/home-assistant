"""HTTP endpoint for the lizaIP Image Server.

    GET /api/imgserv/<source>:<value>?<options>

**Sources** — ``mdi:``, ``logo:``, ``text:``, ``media:``, ``history:``, and any
icon set the browser registered, ``phu:`` among them (``render_custom.py``).
A picture of tile size (no ``box``) is cut by ``radius=`` (percent, 0 square,
100 circle): a ``media:`` picture (default 100) and any other picture on a
``bg`` (default 0), but never words (``text:``); any other size, and any
``box`` piece, stays square so the tiles meet.

**Options**, all optional, all shared by every source:

======================  ==================================================
``size``                ``tile`` (60×60), ``title`` (200×60), ``WxH``, ``N``
``box``                 ``x,y,w,h`` — answer with that piece of the sized
                        image, for cutting one picture into several buttons
``fg`` (alias ``color``)  foreground: ``RRGGBB``, ``RRGGBBAA`` or a name
``bg``                  background mounted behind it; default transparent
``mode``                ``dark``/``light`` — a default ``fg``, never a ``bg``
``crop``                trim the transparent margin (on; text: to the font's band; off with a bg)
``alpha``               keep the alpha channel instead of flattening to black
``percent``             0–100 fill level via alpha: bottom stays opaque,
                        upper remainder is dimmed to ``PERCENT_TINT_ALPHA``
``radius``              0–100 corner radius of a whole picture, 100 = round; see above
``font``                font ID, ``text:`` only
``font_size``           size in pixels, ``text:`` only (default: the symbolic
                        ``size``'s font size, else the image height)
``hours``/``days``      the period a ``history:`` graph covers, up to a week
``start_time``,         an absolute period for a ``history:`` graph, instead
``end_time``            of the moving one ``hours``/``days`` ask for
======================  ==================================================

``fg`` and ``bg`` may each be ``linear_gradient(A,B,...)``, running through its
colours spaced evenly from top to bottom: a ``bg`` over the whole picture, an
``fg`` over the height of what was drawn in it.

The query is parsed once into :class:`options._Options`, each handler answers
only "what does this subject look like", and :meth:`LizaIPImageView.get`
finishes every response the same way — see the handler note below.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, replace
from functools import partial
from typing import Any
from urllib.parse import parse_qsl, unquote

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant
from multidict import MultiDict
from PIL import Image

from ..shared.history import is_servable
from . import media_refs
from .const import IMG_PATH, TRANSPARENT
from .fonts import www_fonts_dir
from .options import _ImgservError, _Options
from .render import fade_ink, finalize_png
from .render_caption import compose_parts
from .render_history import async_history_points, render_history
from .render_logo import render_logo
from .render_mdi import render_mdi_icon
from .render_media import _handle_media
from .render_text import render_text, render_text_fitted
from .source_parse import (
    custom_icon_prefixes,
    has_source_type,
    is_address,
    split_source_parts,
)

_LOGGER = logging.getLogger(__name__)

# Transport policy: how this endpoint answers, not what an image looks like,
# so these belong to the HTTP layer rather than const.py.

# Sent with every generated image. An hour is long enough that a page of tiles
# costs one render pass, short enough that a changed logo appears the same day;
# callers that need to defeat it add a version parameter to the URL.
_CACHE_HEADERS = {"Cache-Control": "public, max-age=3600"}
# A fetched picture may be a camera frame or a cover behind a token: no shared
# cache may keep it.
_PRIVATE_CACHE_HEADERS = {"Cache-Control": "private, max-age=3600"}

# Unbounded text drives an expensive layout pass in render_text — cap it well
# above any realistic tile/title label to bound per-request CPU cost.
_MAX_TEXT_LENGTH = 200
# What one request may draw: a title of a few marks, words and covers.
_MAX_PARTS = 8
_MAX_MEDIA_PARTS = 4
_BG_CORNER_PERCENT = 0


def _cut_box(image: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    """The ``x,y,w,h`` piece of *image*, in exactly the size that was asked for.

    Where the box reaches past the edge the piece is transparent there rather
    than short: nine tiles of a picture whose size does not divide evenly stay
    nine tiles of one size, and the device's buttons stay a grid.
    """
    x, y, w, h = box
    return image.convert("RGBA").crop((x, y, x + w, y + h))


def _split_parts(source: str) -> tuple[str, ...]:
    """`split_source_parts`, with the cap every part of it is held to.

    The rule lives in `imgserv/source_parse.py` so that the device's URL builder
    and the panel's preview can read a title the same way; only the refusal is
    this module's business, because only this module renders.
    """
    parts = split_source_parts(source)
    if not parts:
        raise _ImgservError(400, "Provide a source (mdi:name, text:string, media:url)")
    # Every part is rendered and every picture fetched: one request must not
    # fan out into an unbounded number of either.
    if len(parts) > _MAX_PARTS:
        raise _ImgservError(400, f"at most {_MAX_PARTS} parts")
    if sum(p.startswith("media:") for p in parts) > _MAX_MEDIA_PARTS:
        raise _ImgservError(400, f"at most {_MAX_MEDIA_PARTS} pictures")
    for part in parts:
        # Read as rendered so bare words (no `text:`) share the same cap:
        # render_text lays them out repeatedly as they shrink to fit.
        stype, value = _split_source(part)
        if stype == "text" and len(value) > _MAX_TEXT_LENGTH:
            raise _ImgservError(400, f"text exceeds {_MAX_TEXT_LENGTH} characters")
    return parts


def _split_source(source: str) -> tuple[str, str]:
    """Split ``type:value``.

    A source written with no ``type:`` is words: ``hello`` and ``Küche 2``
    are drawn as ``text:`` would draw them. In words, ``\\:`` is a colon that
    starts nothing -- ``text\\:`` draws "text:". An unknown type stays an
    error rather than words: it may be an icon set the panel has not
    registered yet, and a picture of its name would be cached in its place.
    """
    if not source:
        raise _ImgservError(400, "Provide a source (mdi:name, text:string, media:url)")

    if not has_source_type(source) and not is_address(source):
        return "text", _unescaped(source)

    source_type, value = source.split(":", 1)

    if source_type == "text":
        # Strip surrounding quotes from text values
        if len(value) >= 2 and (value[0] == value[-1]) and value[0] in ('"', "'"):
            value = value[1:-1]
        value = _unescaped(value)

    return source_type, value


def _unescaped(words: str) -> str:
    """Replace escaped ``\\:`` with literal ``:``."""
    return words.replace("\\:", ":")


def _source_def_for(source_type: str) -> _Source:
    """Return the renderer definition for *source_type*, including custom icon sets."""
    source_def = _SOURCES.get(source_type)
    if source_def is None and source_type in custom_icon_prefixes():
        source_def = _Source(partial(_handle_custom, source_type=source_type))
    if source_def is None:
        raise _ImgservError(400, f"Unknown source type: '{source_type}'")
    return source_def


def _png_response(
    data: bytes, content_type: str = "image/png", *, private: bool = False,
) -> web.Response:
    """Return a cached PNG response."""
    headers = _PRIVATE_CACHE_HEADERS if private else _CACHE_HEADERS
    return web.Response(body=data, content_type=content_type, headers=headers)


def _resolve_reference(
    source: str, query: Mapping[str, str],
) -> tuple[str, Mapping[str, str]]:
    """Expand ``ref:<djb2>`` back into the request it stands for.

    A reference stands for a whole URL -- source *and* options -- so it is
    expanded before anything is parsed and then read exactly as the
    spelled-out URL would have been. The stored source part is still
    percent-encoded, as in a real path, so it holds no literal ``?``.

    TEMPORARY: remove once LZIP-8 is implemented (see ``media_refs``).
    """
    if not source.startswith("ref:"):
        return source, query

    key = source[len("ref:"):]
    stored = media_refs.lookup(key)
    if stored is None:
        raise _ImgservError(404, f"Unknown reference '{key}'")

    path, _, raw_query = stored.partition("?")
    return unquote(path), MultiDict(parse_qsl(raw_query))


# ═══════════════════════════════════════════════════════════════════════════
# The view
# ═══════════════════════════════════════════════════════════════════════════

class LizaIPImageView(HomeAssistantView):
    """Serve dynamically generated PNG images.

    URL:  /api/imgserv/{source_type}:{value}?size=&fg=&bg=&crop=&alpha=&percent=&font=&hours=
    Examples:
        /api/imgserv/mdi:play-circle?fg=FFFFFF&size=100x200
        /api/imgserv/mdi:battery?fg=green&percent=40&size=tile
        /api/imgserv/text:22°C?fg=FF8800&size=64x64&font=roboto-light&font_size=28
        /api/imgserv/logo:spotify?size=60
        /api/imgserv/history:sensor.outdoor_temperature?hours=24&size=title&fg=FF8800
        /api/imgserv/history:sensor.outdoor_temperature?days=7&size=title
        /api/imgserv/history:sensor.house_power?start_time=2026-10-10T08:00:00Z&end_time=2026-10-10T20:00:00Z
    """

    url = IMG_PATH + "/{source:.+}"
    extra_urls = [IMG_PATH + "/"]
    name = "api:imgserv"
    requires_auth = False

    async def get(self, request: web.Request, source: str = "") -> web.Response:
        """Parse, dispatch, compose, and finalize a PNG response."""
        hass: HomeAssistant = request.app["hass"]
        _LOGGER.debug("imgserv GET %s", request.rel_url)
        started = time.monotonic()

        try:
            source, query = _resolve_reference(source, request.query)
            options = _Options.from_query(query)
            parts = _split_parts(source)
            resolved = []
            for part in parts:
                stype, value = _split_source(part)
                resolved.append((stype, value, _source_def_for(stype)))
            # Words beside a picture are rendered by the compositor, not by
            # the `text:` handler: only there is there a size to draw them at,
            # because a mark is sized from the words it stands next to.
            rendered: list[Any] = []
            for stype, value, source_def in resolved:
                if len(resolved) > 1:
                    if stype == "text":
                        rendered.append(value)
                        continue
                    if stype == "logo":
                        # A colour asked for a title is spent on its words and
                        # its marks; a brand beside them keeps its own.
                        rendered.append(
                            await source_def.handler(hass, value, options.untinted())
                        )
                        continue
                rendered.append(await source_def.handler(hass, value, options))
        except _ImgservError as err:
            return web.Response(status=err.status, text=err.message)

        if len(rendered) > 1:
            # Before `finalize_png`, so the composed picture is cropped,
            # dimmed, mounted and encoded as one subject -- the same five
            # steps every single-part image walks.
            try:
                image = await hass.async_add_executor_job(
                    partial(
                        compose_parts,
                        rendered,
                        options.width,
                        options.height,
                        options.fg,
                        options.font_size,
                        options.font_id,
                        www_fonts_dir(hass),
                        options.emoji,
                    )
                )
            except Exception:
                _LOGGER.error("Composite render error for %r", source, exc_info=True)
                return web.Response(status=500, text="Render error")
        else:
            image = rendered[0]

        # Cropping, mounting and PNG encoding are CPU work; running them on the
        # event loop stalls parallel tile requests and the device websocket.
        response = _png_response(
            *await hass.async_add_executor_job(
                _finish, image, options, _crop_mode(options, resolved),
                not any(stype == "text" for stype, _value, _def in resolved),
            ),
            private=any(stype == "media" for stype, _value, _def in resolved),
        )
        _LOGGER.debug(
            "imgserv answered %s in %d ms",
            str(request.rel_url)[:60], (time.monotonic() - started) * 1000,
        )
        return response


# Per-source handlers return only a PIL image ("what does this subject look
# like?"); get() runs the shared pipeline (autocrop -> percent -> bg -> PNG)
# once for every source so no source can silently skip a step.


async def _render_icon(
    hass: HomeAssistant, render_fn: Callable[..., Image.Image | None], value: str, label: str,
    options: _Options, **kwargs: Any,
) -> Image.Image:
    """Run an icon renderer in the executor and translate its failures.

    Shared by ``mdi``, ``logo`` and the browser icon sets: same dispatch, same
    error mapping, different function and extra kwargs.
    """
    if not value:
        raise _ImgservError(400, f"Missing {label}")
    try:
        img = await hass.async_add_executor_job(
            partial(render_fn, value, options.width, options.height, options.fg, **kwargs)
        )
    except ValueError as err:
        raise _ImgservError(404, f"{label} '{value}' not found") from err
    except Exception as err:
        _LOGGER.error("%s render error for %r", label, value, exc_info=True)
        raise _ImgservError(500, "Render error") from err
    if img is None:
        raise _ImgservError(404, f"{label} '{value}' not found")
    return img


async def _handle_mdi(hass: HomeAssistant, value: str, options: _Options) -> Image.Image:
    return await _render_icon(hass, render_mdi_icon, value, "MDI icon", options)


async def _handle_custom(
    hass: HomeAssistant, value: str, options: _Options, *, source_type: str,
) -> Image.Image:
    """An icon set registered in the browser, drawn from its file or an upload.

    A name in neither (after a fresh look at the files) is noted, so the panel
    can fetch it the next time it opens.
    """
    from .render_custom import get_custom_icons  # needs the root const; see __init__

    icons = get_custom_icons(hass)
    if icons is None:
        raise _ImgservError(404, f"{source_type} icon '{value}' not found")
    if not icons.has(source_type, value):
        await icons.async_scan_if_stale()
    if not icons.has(source_type, value):
        icons.note_missing(source_type, value)
    return await _render_icon(
        hass, partial(icons.render, source_type), value, f"{source_type} icon", options,
    )


async def _handle_logo(hass: HomeAssistant, value: str, options: _Options) -> Image.Image:
    """Native colours unless the caller asked for a colour of their own.

    ``mode`` alone is not such an ask — it only supplies a default foreground —
    so it still prefers a PNG's own colours where one exists.
    """
    return await _render_icon(
        hass, render_logo, value, "Logo", options,
        native_color=not options.explicit_fg and not options.mode,
        prefer_native_png=bool(options.mode) and not options.explicit_fg,
    )


async def _handle_text(hass: HomeAssistant, value: str, options: _Options) -> Image.Image:
    if not value:
        raise _ImgservError(400, "Missing text (e.g. text:Hello)")
    # A font size the caller named is theirs to keep, however wide the words
    # come out -- the device scrolls a title. Without one, the words are made
    # to fit the picture asked for: a tile does not scroll.
    draw = render_text if options.explicit_font_size else render_text_fitted
    return await hass.async_add_executor_job(partial(
        draw, value, options.width, options.height, options.fg,
        options.font_size, options.font_id, www_fonts_dir(hass), emoji=options.emoji,
    ))


async def _handle_history(hass: HomeAssistant, value: str, options: _Options) -> Image.Image:
    entity_id = value.strip().lower()
    if not entity_id:
        raise _ImgservError(400, "Missing entity (e.g. history:sensor.temperature)")
    # Only what a remote's page or the admin panel asked for (shared/history.py).
    if not is_servable(entity_id):
        raise _ImgservError(403, f"No history image uses '{entity_id}'")
    try:
        points, start, end = await async_history_points(hass, entity_id, *options.period)
    except KeyError as err:
        raise _ImgservError(503, "The recorder is not running") from err
    return await hass.async_add_executor_job(
        render_history, points, start, end, options.width, options.height, options.fg,
    )


def _finish(
    image: Image.Image, options: _Options, crop: bool | str, rounded: bool = True,
) -> tuple[bytes, str]:
    """Box, fill and finalize *image* -- every step after the renderer.

    A picture on a painted ``bg`` is cut by ``radius`` as a cover is, unless
    it is *rounded* ``False`` (words) or a ``box=`` piece.
    """
    if options.box:
        # The piece asked for is the picture from here on: a `bg=` fills
        # the tile rather than the whole image it was cut from.
        image = _cut_box(image, options.box)
        options = replace(options, width=image.width, height=image.height)

    image = fade_ink(_fill_requested_size(image, options), options.fg_fade)
    round_opts = options if (rounded and options.bg[3]) else None
    return finalize_png(
        image, options.keep_alpha, options.percent, options.bg, crop=crop,
        bg_fade=options.bg_fade, round_options=round_opts, round_default=_BG_CORNER_PERCENT,
    )


def _fill_requested_size(image: Image.Image, options: _Options) -> Image.Image:
    """*image* centred on the whole size asked for, when a ``bg=`` paints it.

    A background is meant to fill the picture asked for, but some renderers
    size their canvas to the subject -- ``text:`` to its words -- and the
    background would cover only that. Never shrinks: words wider than the
    strip keep their width, as the device scrolls them.
    """
    if options.bg[3] == 0:
        return image
    width, height = max(image.width, options.width), max(image.height, options.height)
    if (width, height) == image.size:
        return image
    canvas = Image.new("RGBA", (width, height), TRANSPARENT)
    canvas.paste(
        image.convert("RGBA"), ((width - image.width) // 2, (height - image.height) // 2),
    )
    return canvas


def _crop_mode(options: _Options, resolved: list[tuple[str, str, _Source]]) -> bool | str:
    """What ``finalize_png`` crops: the most careful mode among the parts.

    Nothing when a ``bg=`` paints something: the background is meant to fill
    the whole picture asked for, and a crop would shrink it to the subject.
    Nothing either when a ``box=`` named the piece to answer with -- trimming
    a tile to its ink would leave the tiles beside it out of line.
    """
    if not options.crop or options.bg[3] > 0 or options.box:
        return False
    modes = {d.crop for _, _, d in resolved}
    if "none" in modes:
        return False
    return "vertical" if "vertical" in modes else True


#: A source type's renderer: ``(hass, value, options)`` to the subject's image.
_Handler = Callable[[HomeAssistant, str, _Options], Awaitable[Image.Image]]


@dataclass(frozen=True)
class _Source:
    """One source type: how to render it, and whether ``?crop=`` means anything.

    ``crop`` is what ``?crop=`` does to it: ``"full"`` trims every transparent
    margin, ``"vertical"`` cuts top and bottom only, ``"none"`` leaves it alone.

    ``text`` crops vertically, to the band ``render_text`` records: the font's
    full reach above and below the baseline, not the ink -- so "Hi" and "Hg"
    still come back the same size on the same line across a row of tiles.
    """

    handler: _Handler
    crop: str = "full"


# One entry per source_parse.SOURCE_TYPES; test_source_types keeps them in step.
_SOURCES: dict[str, _Source] = {
    "mdi": _Source(_handle_mdi),
    "logo": _Source(_handle_logo),
    "text": _Source(_handle_text, crop="vertical"),
    "media": _Source(_handle_media),
    "history": _Source(_handle_history, crop="none"),
}
