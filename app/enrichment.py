import logging
import re
from collections.abc import Callable
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlparse

import httpx

log = logging.getLogger(__name__)

_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)


MAXIMUM_REDIRECTS = 3
MAXIMUM_BODY_BYTES = 1024 * 1024

ClientFactory = Callable[..., httpx.AsyncClient]

_EMPTY_ENRICHMENT: dict[str, Any] = {"title": None, "description": None, "image_url": None, "print_settings": None}


def _makerworld_print_settings(data: dict[str, Any]) -> dict[str, Any]:
    """Project settings and compatibility of the first instance of a MakerWorld design."""
    instance = next(iter(data.get("instances", [])), None)
    if not instance:
        return {}
    extension = instance.get("extention", {}) or {}
    project_settings = extension.get("modelInfo", {}).get("projectSettings", {}) or {}
    compatibility = extension.get("modelInfo", {}).get("compatibility", {}) or {}
    settings: dict[str, Any] = {}
    if project_settings.get("layerHeight"):
        settings["layer_height"] = str(project_settings["layerHeight"]) + "mm"
    if project_settings.get("wallLoops"):
        settings["walls"] = project_settings["wallLoops"]
    if project_settings.get("sparseInfillDensity"):
        settings["infill"] = project_settings["sparseInfillDensity"]
    if compatibility.get("nozzleDiameter"):
        settings["nozzle"] = str(compatibility["nozzleDiameter"]) + "mm"
    if compatibility.get("devProductName"):
        settings["printer"] = compatibility["devProductName"]
    return settings


async def _fetch_makerworld(url: str, client_factory: ClientFactory = httpx.AsyncClient) -> dict[str, Any]:
    """MakerWorld: uses public JSON API — returns title, cover, and print settings."""
    match = re.search(r"makerworld\.com/[^/]+/models/(\d+)", url)
    if not match:
        return dict(_EMPTY_ENRICHMENT)
    async with client_factory(timeout=10) as client:
        response = await client.get(f"https://makerworld.com/api/v1/design-service/design/{match.group(1)}")
        response.raise_for_status()
        data = response.json()
    return {
        "title": data.get("title"),
        "description": data.get("summary"),
        "image_url": data.get("coverUrl"),
        "print_settings": _makerworld_print_settings(data) or None,
    }


def _printables_print_settings(model: dict[str, Any]) -> dict[str, Any]:
    settings: dict[str, Any] = {}
    if model.get("layerHeights"):
        settings["layer_height"] = model["layerHeights"]
    if model.get("nozzleDiameters"):
        settings["nozzle"] = model["nozzleDiameters"]
    materials = [material["name"] for material in (model.get("materials") or []) if material.get("name")]
    if materials:
        settings["material"] = ", ".join(materials)
    if model.get("weight"):
        settings["weight_g"] = str(model["weight"]) + "g"
    if model.get("numPieces"):
        settings["parts"] = str(model["numPieces"])
    return settings


async def _fetch_printables(url: str, client_factory: ClientFactory = httpx.AsyncClient) -> dict[str, Any]:
    """Printables: uses public GraphQL API — returns title, cover, and available print settings."""
    match = re.search(r"printables\.com/(?:model|[^/?#]+/models)/(\d+)", url)
    if not match:
        return dict(_EMPTY_ENRICHMENT)
    query = f"""{{ print(id: {match.group(1)}) {{
        name summary image {{ filePath }}
        materials {{ name }} layerHeights nozzleDiameters printDuration weight numPieces
    }} }}"""
    async with client_factory(timeout=10) as client:
        response = await client.post("https://api.printables.com/graphql/", json={"query": query})
        response.raise_for_status()
        data = response.json()
    model = data.get("data", {}).get("print") or {}
    image_path = (model.get("image") or {}).get("filePath")
    return {
        "title": model.get("name"),
        "description": model.get("summary"),
        "image_url": f"https://media.printables.com/{image_path}" if image_path else None,
        "print_settings": _printables_print_settings(model) or None,
    }


class _PageMetadataParser(HTMLParser):
    """Collects the Open Graph meta tags and the text of the first title tag of a page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.properties: dict[str, str] = {}
        self.title_text: str | None = None
        self.inside_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "title" and self.title_text is None:
            self.inside_title = True
            self.title_text = ""
        if tag == "meta":
            self.remember_property(dict(attrs))

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.inside_title = False

    def handle_data(self, data: str) -> None:
        if self.inside_title and self.title_text is not None:
            self.title_text += data

    def remember_property(self, attributes: dict[str, str | None]) -> None:
        name = (attributes.get("property") or "").lower()
        content = attributes.get("content")
        if name.startswith("og:") and content is not None:
            self.properties.setdefault(name[3:], content.strip())


def _read_page_metadata(html: str) -> _PageMetadataParser:
    parser = _PageMetadataParser()
    parser.feed(html)
    parser.close()
    return parser


def _find_page_title(metadata: _PageMetadataParser) -> str | None:
    title = metadata.properties.get("title")
    if title:
        return title
    stripped = (metadata.title_text or "").strip()
    return stripped or None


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
    metadata = _read_page_metadata(html)
    return {
        "title": _find_page_title(metadata),
        "description": metadata.properties.get("description"),
        "image_url": metadata.properties.get("image"),
        "print_settings": None,
    }


def _is_http_url(url: str) -> bool:
    return urlparse(url).scheme in ("http", "https")


def _is_host_or_subdomain(url: str, domain: str) -> bool:
    hostname = (urlparse(url).hostname or "").lower()
    return hostname == domain or hostname.endswith("." + domain)


async def fetch_og(url: str, client_factory: ClientFactory = httpx.AsyncClient) -> dict[str, Any]:
    """Fetch enrichment metadata from a URL.

    Uses site-specific APIs where available, falls back to Open Graph scraping.
    Returns: {title, description, image_url, print_settings?}
    """
    try:
        if not _is_http_url(url):
            return dict(_EMPTY_ENRICHMENT)
        if _is_host_or_subdomain(url, "makerworld.com"):
            return await _fetch_makerworld(url, client_factory)
        if _is_host_or_subdomain(url, "printables.com"):
            return await _fetch_printables(url, client_factory)
        return await _fetch_open_graph(url, client_factory)
    except Exception as exc:
        log.warning("enrichment fetch failed for %s: %s", url, exc)
        return dict(_EMPTY_ENRICHMENT)
