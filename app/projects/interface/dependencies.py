"""The providers of the project routes. A test replaces one in `app.dependency_overrides` with a fake."""

from typing import Annotated

from fastapi import Depends, Request

from app.projects.application.link_enrichment import LinkEnrichment, LinkReader
from app.projects.application.ports import ProjectCache, ProjectRepository
from app.routes.dependencies import provide_cache, provide_project_repository


def provide_link_reader(request: Request) -> LinkReader:
    return request.app.state.link_reader


def provide_link_enrichment(
    projects: Annotated[ProjectRepository, Depends(provide_project_repository)],
    cache: Annotated[ProjectCache, Depends(provide_cache)],
    read_link: Annotated[LinkReader, Depends(provide_link_reader)],
) -> LinkEnrichment:
    return LinkEnrichment(projects, cache, read_link)


LinkEnrichmentService = Annotated[LinkEnrichment, Depends(provide_link_enrichment)]
