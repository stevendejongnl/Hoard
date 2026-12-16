"""The providers of the history and print routes. A test replaces the collaborators they are built from."""

from typing import Annotated

from fastapi import Depends

from app.printing.application.cost_booking import CostSources
from app.printing.application.cost_restore import CostRestore
from app.printing.application.history_page import HistoryPage
from app.printing.application.photo_album import PhotoAlbum
from app.printing.application.print_detail import PrintDetails
from app.printing.application.spool_assignment import SpoolAssignment
from app.printing.interface.dependencies import Adapters
from app.routes.dependencies import (
    Cache,
    GcodeMetaReader,
    HomeAssistant,
    Influx,
    Moonraker,
    PhotosDirectory,
    PrintDetailCountStore,
    PrintJobStore,
    PrintPhotoStore,
    ProjectStore,
    SpoolStore,
)


def provide_history_page(
    moonraker: Moonraker,
    influx: Influx,
    detail_counts: PrintDetailCountStore,
    spools: SpoolStore,
    projects: ProjectStore,
    cache: Cache,
) -> HistoryPage:
    return HistoryPage(moonraker, influx, detail_counts, spools, projects, cache)


def provide_cost_sources(moonraker: Moonraker, influx: Influx, home_assistant: HomeAssistant) -> CostSources:
    return CostSources(moonraker, influx, home_assistant)


Sources = Annotated[CostSources, Depends(provide_cost_sources)]


def provide_spool_assignment(
    sources: Sources, spools: SpoolStore, projects: ProjectStore, cache: Cache
) -> SpoolAssignment:
    return SpoolAssignment(sources, spools, projects, cache)


def provide_cost_restore(sources: Sources, spools: SpoolStore, cache: Cache) -> CostRestore:
    return CostRestore(sources, spools, cache)


def provide_print_details(
    moonraker: Moonraker,
    influx: Influx,
    print_jobs: PrintJobStore,
    print_photos: PrintPhotoStore,
    spools: SpoolStore,
    projects: ProjectStore,
    read_gcode_meta: GcodeMetaReader,
    cache: Cache,
) -> PrintDetails:
    return PrintDetails(moonraker, influx, print_jobs, print_photos, spools, projects, read_gcode_meta, cache)


def provide_photo_album(
    print_photos: PrintPhotoStore, adapters: Adapters, photos_root: PhotosDirectory, cache: Cache
) -> PhotoAlbum:
    return PhotoAlbum(print_photos, adapters.photo_files(photos_root), cache)


History = Annotated[HistoryPage, Depends(provide_history_page)]
Assignment = Annotated[SpoolAssignment, Depends(provide_spool_assignment)]
Restore = Annotated[CostRestore, Depends(provide_cost_restore)]
Details = Annotated[PrintDetails, Depends(provide_print_details)]
Album = Annotated[PhotoAlbum, Depends(provide_photo_album)]
