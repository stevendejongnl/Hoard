"""Reading the pages behind the links of a project, and what that gives the project."""

import logging
from typing import Any, Protocol

from app.projects.application.ports import PROJECT_LIST_KEY, ProjectRepository
from app.projects.domain.link_metadata import cover_of_enriched_link
from app.shared.application.ports import Cache

log = logging.getLogger(__name__)


class LinkReader(Protocol):
    async def __call__(self, url: str) -> dict[str, Any]: ...


class LinkEnrichment:
    def __init__(self, projects: ProjectRepository, cache: Cache, read_link: LinkReader) -> None:
        self.projects = projects
        self.cache = cache
        self.read_link = read_link

    async def enrich_link(self, project_id: int, link_id: int, url: str) -> None:
        try:
            await self.store_what_the_link_gives(project_id, link_id, url)
        finally:
            await self.cache.invalidate(PROJECT_LIST_KEY, f"project:{project_id}")

    async def store_what_the_link_gives(self, project_id: int, link_id: int, url: str) -> None:
        metadata = await self.read_link(url)
        if not any(metadata.values()):
            return
        await self.projects.set_link_meta(link_id, metadata)
        await self.set_cover_from(project_id, link_id, metadata)

    async def set_cover_from(self, project_id: int, link_id: int, metadata: dict[str, Any]) -> None:
        project = await self.projects.get_project(project_id)
        if not project:
            return
        cover = cover_of_enriched_link(project.get("cover_url"), metadata)
        if cover:
            await self.projects.set_project_cover(project_id, cover, link_id)

    async def enrich_existing_links(self) -> None:
        """Backfill the links that were added before this feature. Runs once at startup."""
        links = await self.projects.list_unenriched_links()
        if not links:
            return
        log.info("enrichment: backfilling %d existing link(s)", len(links))
        for link in links:
            await self.enrich_link(link["project_id"], link["id"], link["url"])
        log.info("enrichment: backfill complete")
