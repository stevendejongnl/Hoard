"""What is read from the link of a project: the Open Graph tags of a page, and the answers of the MakerWorld and
Printables APIs. The domain holds the reading; the infrastructure holds the requests."""

import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlparse

EMPTY_LINK_METADATA: dict[str, Any] = {"title": None, "description": None, "image_url": None, "print_settings": None}


def empty_link_metadata() -> dict[str, Any]:
    return dict(EMPTY_LINK_METADATA)


def is_http_url(url: str) -> bool:
    return urlparse(url).scheme in ("http", "https")


def is_host_or_subdomain(url: str, domain: str) -> bool:
    hostname = (urlparse(url).hostname or "").lower()
    return hostname == domain or hostname.endswith("." + domain)


def makerworld_design_id(url: str) -> str | None:
    match = re.search(r"makerworld\.com/[^/]+/models/(\d+)", url)
    return match.group(1) if match else None


def printables_model_id(url: str) -> str | None:
    match = re.search(r"printables\.com/(?:model|[^/?#]+/models)/(\d+)", url)
    return match.group(1) if match else None


def makerworld_print_settings(data: dict[str, Any]) -> dict[str, Any]:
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


def makerworld_metadata(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "title": data.get("title"),
        "description": data.get("summary"),
        "image_url": data.get("coverUrl"),
        "print_settings": makerworld_print_settings(data) or None,
    }


def printables_print_settings(model: dict[str, Any]) -> dict[str, Any]:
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


def printables_metadata(answer: dict[str, Any]) -> dict[str, Any]:
    model = answer.get("data", {}).get("print") or {}
    image_path = (model.get("image") or {}).get("filePath")
    return {
        "title": model.get("name"),
        "description": model.get("summary"),
        "image_url": f"https://media.printables.com/{image_path}" if image_path else None,
        "print_settings": printables_print_settings(model) or None,
    }


class PageMetadataParser(HTMLParser):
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


def read_page_metadata(html: str) -> PageMetadataParser:
    parser = PageMetadataParser()
    parser.feed(html)
    parser.close()
    return parser


def find_page_title(metadata: PageMetadataParser) -> str | None:
    title = metadata.properties.get("title")
    if title:
        return title
    stripped = (metadata.title_text or "").strip()
    return stripped or None


def open_graph_metadata(html: str) -> dict[str, Any]:
    metadata = read_page_metadata(html)
    return {
        "title": find_page_title(metadata),
        "description": metadata.properties.get("description"),
        "image_url": metadata.properties.get("image"),
        "print_settings": None,
    }


def cover_of_enriched_link(current_cover_url: str | None, metadata: dict[str, Any]) -> str | None:
    """The image of a link becomes the cover of a project that has none."""
    if current_cover_url:
        return None
    return metadata.get("image_url") or None
