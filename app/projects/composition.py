"""The one file of the projects context that the rest of the app imports besides its contracts.

The database runs the schema step of the projects; the composition root builds the repository and the link enrichment
and the app includes the project router. The adapters of the project service are built from the collaborators of a request.
"""

from app.projects.application.link_enrichment import LinkEnrichment
from app.projects.application.ports import ProjectAdapters
from app.projects.infrastructure.in_memory_projects import InMemoryProjectRepository
from app.projects.infrastructure.link_reader import fetch_og
from app.projects.infrastructure.printer_gateway import InfluxCostLookup, MoonrakerJobReader, MoonrakerPrinterFiles
from app.projects.infrastructure.schema import create_project_schema
from app.projects.infrastructure.sqlite_projects import SqliteProjectRepository
from app.projects.infrastructure.uploads_folder import UploadsFolder
from app.projects.interface.routes import router


def project_adapters() -> ProjectAdapters:
    return ProjectAdapters(
        uploads=UploadsFolder,
        printer_files=MoonrakerPrinterFiles,
        jobs=MoonrakerJobReader,
        costs=InfluxCostLookup,
    )


__all__ = [
    "InMemoryProjectRepository",
    "LinkEnrichment",
    "SqliteProjectRepository",
    "create_project_schema",
    "fetch_og",
    "project_adapters",
    "router",
]
