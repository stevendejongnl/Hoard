"""The providers of the project routes. A test replaces one in `app.dependency_overrides` with a fake."""

from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request

from app.background_tasks import run_in_background
from app.influx import InfluxClient
from app.platform.moonraker.client import MoonrakerClient
from app.projects.application.link_enrichment import LinkEnrichment, LinkReader
from app.projects.application.ports import ProjectAdapters, ProjectRepository
from app.projects.application.service import ProjectService
from app.routes.dependencies import (
    provide_cache,
    provide_influx,
    provide_moonraker,
    provide_project_repository,
    provide_uploads_directory,
)
from app.shared.application.ports import Cache


def provide_link_reader(request: Request) -> LinkReader:
    return request.app.state.link_reader


def provide_project_adapters(request: Request) -> ProjectAdapters:
    return request.app.state.project_adapters


def provide_link_enrichment(
    projects: Annotated[ProjectRepository, Depends(provide_project_repository)],
    cache: Annotated[Cache, Depends(provide_cache)],
    read_link: Annotated[LinkReader, Depends(provide_link_reader)],
) -> LinkEnrichment:
    return LinkEnrichment(projects, cache, read_link)


LinkEnrichmentService = Annotated[LinkEnrichment, Depends(provide_link_enrichment)]


def provide_project_service(
    projects: Annotated[ProjectRepository, Depends(provide_project_repository)],
    cache: Annotated[Cache, Depends(provide_cache)],
    uploads_directory: Annotated[Path, Depends(provide_uploads_directory)],
    moonraker: Annotated[MoonrakerClient, Depends(provide_moonraker)],
    influx: Annotated[InfluxClient, Depends(provide_influx)],
    enrichment: Annotated[LinkEnrichment, Depends(provide_link_enrichment)],
    adapters: Annotated[ProjectAdapters, Depends(provide_project_adapters)],
) -> ProjectService:
    return ProjectService(
        projects,
        cache,
        adapters.uploads(uploads_directory),
        adapters.printer_files(moonraker),
        adapters.jobs(moonraker),
        adapters.costs(influx),
        enrichment.enrich_link,
        run_in_background,
    )


Projects = Annotated[ProjectService, Depends(provide_project_service)]
