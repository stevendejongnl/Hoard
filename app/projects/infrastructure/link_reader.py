import logging
from collections.abc import Callable
from typing import Any

import httpx

from app.projects.domain.link_metadata import (
    empty_link_metadata,
    is_host_or_subdomain,
    is_http_url,
    makerworld_design_id,
    makerworld_metadata,
    open_graph_metadata,
    printables_metadata,
    printables_model_id,
)

log = logging.getLogger(__name__)

_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)


MAXIMUM_REDIRECTS = 3
MAXIMUM_BODY_BYTES = 1024 * 1024

ClientFactory = Callable[..., httpx.AsyncClient]


async def _fetch_makerworld(url: str, client_factory: ClientFactory = httpx.AsyncClient) -> dict[str, Any]:
    """MakerWorld: uses public JSON API — returns title, cover, and print settings."""
    design_id = makerworld_design_id(url)
    if not design_id:
        return empty_link_metadata()
    async with client_factory(timeout=10) as client:
        response = await client.get(f"https://makerworld.com/api/v1/design-service/design/{design_id}")
        response.raise_for_status()
        return makerworld_metadata(response.json())


async def _fetch_printables(url: str, client_factory: ClientFactory = httpx.AsyncClient) -> dict[str, Any]:
    """Printables: uses public GraphQL API — returns title, cover, and available print settings."""
    model_id = printables_model_id(url)
    if not model_id:
        return empty_link_metadata()
    query = f"""{{ print(id: {model_id}) {{
        name summary image {{ filePath }}
        materials {{ name }} layerHeights nozzleDiameters printDuration weight numPieces
    }} }}"""
    async with client_factory(timeout=10) as client:
        response = await client.post("https://api.printables.com/graphql/", json={"query": query})
        response.raise_for_status()
        return printables_metadata(response.json())


async def _read_limited_text(response: httpx.Response, limit: int = MAXIMUM_BODY_BYTES) -> str:
    """The start of the body as text: reading stops at the limit."""
    body = b""
    async for chunk in response.aiter_bytes():
        body += chunk[: limit - len(body)]
        if len(body) >= limit:
            break
    return body.decode(response.encoding or "utf-8", errors="replace")


async def _fetch_open_graph(url: str, client_factory: ClientFactory) -> dict[str, Any]:
    """Generic OG scraping (Thingiverse, GitHub, any other URL)."""
    async with client_factory(follow_redirects=True, max_redirects=MAXIMUM_REDIRECTS, timeout=10) as client:
        async with client.stream("GET", url, headers={"User-Agent": _BROWSER_UA}) as response:
            response.raise_for_status()
            html = await _read_limited_text(response)
    return open_graph_metadata(html)


async def fetch_og(url: str, client_factory: ClientFactory = httpx.AsyncClient) -> dict[str, Any]:
    """Fetch enrichment metadata from a URL.

    Uses site-specific APIs where available, falls back to Open Graph scraping.
    Returns: {title, description, image_url, print_settings?}
    """
    try:
        if not is_http_url(url):
            return empty_link_metadata()
        if is_host_or_subdomain(url, "makerworld.com"):
            return await _fetch_makerworld(url, client_factory)
        if is_host_or_subdomain(url, "printables.com"):
            return await _fetch_printables(url, client_factory)
        return await _fetch_open_graph(url, client_factory)
    except Exception as exc:
        log.warning("enrichment fetch failed for %s: %s", url, exc)
        return empty_link_metadata()
