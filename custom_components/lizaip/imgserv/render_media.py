"""Media proxy, SSRF guard, caching, and resizing for ``media:`` sources."""
from __future__ import annotations

from contextlib import asynccontextmanager
import io
import ipaddress
import logging
import socket
import time
from collections.abc import AsyncIterator
from urllib.parse import unquote, urlsplit

import aiohttp
from aiohttp.abc import AbstractResolver, ResolveResult
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from PIL import Image
from yarl import URL

from . import media_hosts
from .options import _ImgservError, _Options
from .render import round_unless_boxed

_LOGGER = logging.getLogger(__name__)

_upstream_failures_logged: set[str] = set()

_MEDIA_MAX_BYTES = 10 * 1024 * 1024
_MEDIA_MAX_PIXELS = 40_000_000
_MEDIA_MAX_REDIRECTS = 3
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_MEDIA_FORMATS = ("JPEG", "PNG", "WEBP", "GIF", "BMP")

# HA paths allowed for unauthenticated media: proxy requests (never imgserv itself).
_HA_PICTURE_PATHS = (
    "/local/",
    "/api/media_player_proxy/",
    "/api/camera_proxy/",
    "/api/image_proxy/",
    "/api/image/serve/",
    "/media/",
)

# Default corner radius (%) for tile-sized media: pictures (100 = circle).
_MEDIA_CORNER_PERCENT = 100

# Scaled media cache by (url, width, height, fit): (expiry, image), oldest first.
_media_cache: dict[tuple[str, int, int, str], tuple[float, Image.Image]] = {}
_MEDIA_CACHE_TTL = 30.0
_MEDIA_CACHE_SIZE = 16
_media_clock = time.monotonic

# Back off briefly when a LAN device (e.g. a sleeping TV) stops answering
# so a page of app tiles does not stall every request for sock_connect.
_MEDIA_TIMEOUT = aiohttp.ClientTimeout(total=10, sock_connect=3)
_UNREACHABLE_FOR = 60.0
_unreachable: dict[str, float] = {}


def _redacted(url: str) -> str:
    """Return *url* without query or fragment so tokens stay out of logs."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}{parts.path}" if parts.netloc else parts.path


def _warn_upstream_once(value: str, status: int) -> None:
    """Log an upstream HTTP error once per URL."""
    if value in _upstream_failures_logged:
        return
    if len(_upstream_failures_logged) >= 100:
        _upstream_failures_logged.clear()
    _upstream_failures_logged.add(value)
    _LOGGER.warning(
        "media: %s answered HTTP %s for %s",
        urlsplit(value).netloc or "HA", status, _redacted(value),
    )


def _check_ha_path(value: str) -> None:
    """Refuse an HA path that is not one of HA's picture paths."""
    path = value.split("?", 1)[0].split("#", 1)[0]
    low = path.lower()
    if ".." in path or "\\" in path or "%2e" in low or "%2f" in low or "%5c" in low:
        raise _ImgservError(403, "Not a picture path")
    if not path.startswith(_HA_PICTURE_PATHS):
        raise _ImgservError(403, "Not a picture path")


def _check_outside_url(value: str) -> None:
    """Refuse a non-http(s) URL or one whose host changes when unquoted."""
    if urlsplit(value).scheme.lower() not in ("http", "https"):
        raise _ImgservError(400, "media: takes an http(s) URL or an HA path")
    if urlsplit(value).netloc.lower() != urlsplit(unquote(value)).netloc.lower():
        raise _ImgservError(400, "Ambiguous media URL")


def _media_url(hass: HomeAssistant, value: str) -> tuple[str, bool]:
    """Return ``(resolved_url, is_internal_ha_path)`` for a ``media:`` value."""
    internal = value.startswith("/") and not value.startswith("//")
    if internal:
        _check_ha_path(value)
    else:
        _check_outside_url(value)

    from homeassistant.helpers.network import get_url
    try:
        ha_base = get_url(hass, prefer_external=False)
    except Exception:
        ha_base = "http://localhost:8123"

    url = f"{ha_base}{value}" if internal else value
    if urlsplit(url).scheme.lower() not in ("http", "https"):
        raise _ImgservError(400, "media: takes an http(s) URL or an HA path")
    return url, internal


async def _resolve_host_ips(
    hass: HomeAssistant, host: str, port: int,
) -> set[ipaddress.IPv4Address | ipaddress.IPv6Address] | None:
    """Resolve *host* to IP addresses, or ``None`` if DNS resolution fails."""
    try:
        return {ipaddress.ip_address(host.split("%", 1)[0])}
    except ValueError:
        pass
    try:
        infos = await hass.loop.getaddrinfo(host, port)
        return {ipaddress.ip_address(str(i[4][0]).split("%", 1)[0]) for i in infos}
    except (OSError, ValueError):
        return None


async def _check_first_host(
    hass: HomeAssistant, url: str,
) -> set[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    """Refuse an outside picture on a non-public host unless HA registered it."""
    parts = urlsplit(url)
    addresses = await _resolve_host_ips(hass, parts.hostname or "", parts.port or 443)
    if not addresses:
        raise _ImgservError(403, "media: host is not public")
    if all(addr.is_global for addr in addresses) or media_hosts.is_known(url):
        return addresses
    raise _ImgservError(403, "media: host is not public")


async def _check_redirect(
    hass: HomeAssistant, current: str, target: str,
) -> set[ipaddress.IPv4Address | ipaddress.IPv6Address] | None:
    """Allow redirects only to http(s) on the same host or a public IP."""
    nxt = urlsplit(target)
    if nxt.scheme.lower() not in ("http", "https") or not nxt.hostname:
        raise _ImgservError(502, "Upstream redirected somewhere else")
    if nxt.hostname.lower() == (urlsplit(current).hostname or "").lower():
        return None
    addresses = await _resolve_host_ips(hass, nxt.hostname, nxt.port or 443)
    if not addresses or not all(addr.is_global for addr in addresses):
        raise _ImgservError(502, "Upstream redirected somewhere else")
    return addresses


class _PinnedResolver(AbstractResolver):
    """Return only the validated IPs for one host, preventing DNS rebinding."""

    def __init__(
        self, host: str, addresses: set[ipaddress.IPv4Address | ipaddress.IPv6Address],
    ) -> None:
        self._host = host.lower()
        self._addresses = sorted(addresses, key=str)

    async def resolve(
        self, host: str, port: int = 0, family: socket.AddressFamily = socket.AF_INET,
    ) -> list[ResolveResult]:
        if host.lower() != self._host:
            raise OSError(f"Refusing unexpected host {host!r}")
        results: list[ResolveResult] = []
        for addr in self._addresses:
            addr_family = socket.AF_INET6 if addr.version == 6 else socket.AF_INET
            if family not in (socket.AF_UNSPEC, addr_family):
                continue
            results.append(
                ResolveResult(
                    hostname=host,
                    host=str(addr),
                    port=port,
                    family=addr_family,
                    proto=socket.IPPROTO_TCP,
                    flags=socket.AI_NUMERICHOST,
                )
            )
        if not results:
            raise OSError(f"No validated address matching family {family} for {host!r}")
        return results

    async def close(self) -> None:
        pass


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host.split("%", 1)[0])
        return True
    except ValueError:
        return False


@asynccontextmanager
async def _get_response(
    session: aiohttp.ClientSession,
    url: str,
    pinned_addrs: set[ipaddress.IPv4Address | ipaddress.IPv6Address] | None,
) -> AsyncIterator[aiohttp.ClientResponse]:
    """Fetch *url*, pinning DNS to *pinned_addrs* for real aiohttp sessions."""
    hostname = (urlsplit(url).hostname or "").lower()
    if pinned_addrs and hostname and not _is_ip_literal(hostname) and isinstance(session, aiohttp.ClientSession):
        connector = aiohttp.TCPConnector(resolver=_PinnedResolver(hostname, pinned_addrs))
        async with aiohttp.ClientSession(connector=connector) as pinned:
            async with pinned.get(
                url, timeout=_MEDIA_TIMEOUT, allow_redirects=False, ssl=_tls_check(url),
            ) as resp:
                yield resp
        return
    async with session.get(
        url, timeout=_MEDIA_TIMEOUT, allow_redirects=False, ssl=_tls_check(url),
    ) as resp:
        yield resp


def _tls_check(url: str) -> bool:
    """Skip TLS verification only for LAN/link-local/loopback/.local devices.

    TVs and local media servers often serve app icons with self-signed certs;
    public hosts still require full TLS verification.
    """
    host = (urlsplit(url).hostname or "").lower()
    if host.endswith(".local"):
        return False
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return True
    return not (addr.is_private or addr.is_link_local or addr.is_loopback)


async def _read_capped(resp: aiohttp.ClientResponse) -> bytes:
    """Read *resp* body, refusing responses exceeding ``_MEDIA_MAX_BYTES``."""
    if (resp.content_length or 0) > _MEDIA_MAX_BYTES:
        raise _ImgservError(502, "Upstream picture is too large")
    body = bytearray()
    async for chunk in resp.content.iter_chunked(64 * 1024):
        body.extend(chunk)
        if len(body) > _MEDIA_MAX_BYTES:
            raise _ImgservError(502, "Upstream picture is too large")
    return bytes(body)


def _host_of(url: str) -> str:
    return (urlsplit(url).netloc or "").lower()


async def _download(
    hass: HomeAssistant, url: str, value: str, *, internal: bool = False,
) -> bytes:
    """Download *url* while enforcing host, redirect, size, and timeout rules."""
    session = async_get_clientsession(hass)
    current = url
    host = _host_of(url)
    pinned_addrs: set[ipaddress.IPv4Address | ipaddress.IPv6Address] | None = None
    if not internal:
        pinned_addrs = await _check_first_host(hass, url)
    if _unreachable.get(host, 0.0) > _media_clock():
        raise _ImgservError(502, "Failed to fetch media image")
    try:
        for _hop in range(_MEDIA_MAX_REDIRECTS + 1):
            async with _get_response(session, current, pinned_addrs) as resp:
                if resp.status in _REDIRECT_STATUSES:
                    location = resp.headers.get("Location")
                    if internal or not location:
                        raise _ImgservError(502, "Upstream redirected somewhere else")
                    target = str(resp.url.join(URL(location)))
                    next_addrs = await _check_redirect(hass, current, target)
                    if next_addrs is not None:
                        pinned_addrs = next_addrs
                    current = target
                    continue
                if resp.status != 200:
                    _warn_upstream_once(value, resp.status)
                    raise _ImgservError(502, "Failed to fetch media image")
                img_bytes = await _read_capped(resp)
                break
        else:
            raise _ImgservError(502, "Upstream redirected too often")
    except _ImgservError:
        raise
    except Exception as exc:
        if isinstance(exc, (aiohttp.ClientConnectionError, TimeoutError)):
            _unreachable[host] = _media_clock() + _UNREACHABLE_FOR
            if len(_unreachable) > 64:
                del _unreachable[next(iter(_unreachable))]
        _LOGGER.warning("media: fetch failed for %s: %s", _redacted(value), exc)
        raise _ImgservError(502, "Failed to fetch media image") from exc
    return img_bytes


def _decode_and_scale(
    img_bytes: bytes, width: int, height: int, fit: str = "contain",
) -> Image.Image | None:
    """Decode allowed raster formats up to ``_MEDIA_MAX_PIXELS`` and resize."""
    try:
        img = Image.open(io.BytesIO(img_bytes), formats=_MEDIA_FORMATS)
        if img.width * img.height > _MEDIA_MAX_PIXELS:
            _LOGGER.warning("media: %dx%d is too large to decode", img.width, img.height)
            return None
        if fit != "fill" and img.width and img.height:
            scale = min(width / img.width, height / img.height)
            width = max(1, round(img.width * scale))
            height = max(1, round(img.height * scale))
        img.draft("RGB", (width, height))
        return img.convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)
    except Exception as exc:
        _LOGGER.warning("media: resize failed: %s", exc)
        return None


async def _fetch_and_scale(
    hass: HomeAssistant, url: str, value: str, width: int, height: int,
    fit: str = "contain", *, internal: bool = False,
) -> Image.Image:
    """Fetch *url* (falling back to cached app icons when offline) and scale it."""
    from ..config.page_templates import app_cache

    started = time.monotonic()
    kept = False
    try:
        img_bytes = await _download(hass, url, value, internal=internal)
    except _ImgservError:
        loaded = await app_cache.async_load_icon(hass, value)
        if loaded is None:
            raise
        img_bytes = loaded
        kept = True
    fetched = time.monotonic()

    img = await hass.async_add_executor_job(_decode_and_scale, img_bytes, width, height, fit)
    _LOGGER.debug(
        "media: %s fetched in %d ms (%d bytes), scaled to %dx%d in %d ms",
        _redacted(value), (fetched - started) * 1000, len(img_bytes), width, height,
        (time.monotonic() - fetched) * 1000,
    )
    if img is None:
        raise _ImgservError(502, "Upstream did not return a picture")
    if not kept:
        await app_cache.async_save_icon(hass, value, img_bytes)
    return img


async def async_fetch_media_bytes(hass: HomeAssistant, value: str) -> bytes:
    """Fetch raw bytes for a ``media:`` value under imgserv's URL/host checks."""
    url, internal = _media_url(hass, value)
    return await _download(hass, url, value, internal=internal)


async def _handle_media(hass: HomeAssistant, value: str, options: _Options) -> Image.Image:
    """Proxy and resize a media thumbnail reachable by Home Assistant."""
    if not value:
        raise _ImgservError(400, "Missing media URL path")
    url, internal = _media_url(hass, value)
    key = (url, options.width, options.height, options.fit)

    cached = _media_cache.get(key)
    if cached is not None and cached[0] > _media_clock():
        return round_unless_boxed(cached[1].copy(), options, _MEDIA_CORNER_PERCENT)

    result = await _fetch_and_scale(
        hass, url, value, options.width, options.height, options.fit, internal=internal,
    )
    _media_cache.pop(key, None)
    _media_cache[key] = (_media_clock() + _MEDIA_CACHE_TTL, result)
    if len(_media_cache) > _MEDIA_CACHE_SIZE:
        del _media_cache[next(iter(_media_cache))]
    return round_unless_boxed(result.copy(), options, _MEDIA_CORNER_PERCENT)
