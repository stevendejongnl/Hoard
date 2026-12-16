"""The one file of the printing context that sees all its layers.

The database runs the schema step of the printing context. The composition root builds the repositories of the print
jobs and photos, the thumbnail cache, the adapters of the file and photo routes and the tracker of the printer state.
The app includes the chunk, file, history and print routers, registers the handlers of the printer, and starts the
poller of the printer state and the reaper of abandoned uploads.
"""

import asyncio
import time
from collections.abc import Coroutine
from functools import partial
from typing import Any

from app.printing.application.ports import PrinterStatusSource, PrintingAdapters
from app.printing.application.printer_state_poller import poll_printer_state
from app.printing.application.printer_state_tracker import PrinterStateTracker
from app.printing.infrastructure.chunk_reaper import run_chunk_reaper
from app.printing.infrastructure.disk_chunk_store import DiskChunkStore
from app.printing.infrastructure.disk_photo_files import DiskPhotoFiles
from app.printing.infrastructure.in_memory_print_jobs import InMemoryPrintJobRepository
from app.printing.infrastructure.in_memory_print_photos import InMemoryPrintPhotoRepository
from app.printing.infrastructure.printer_gateway import MoonrakerThumbnailFiles, read_file_start
from app.printing.infrastructure.schema import create_print_schema
from app.printing.infrastructure.sqlite_print_detail_counts import SqlitePrintDetailCounts
from app.printing.infrastructure.sqlite_print_jobs import SqlitePrintJobRepository
from app.printing.infrastructure.sqlite_print_photos import SqlitePrintPhotoRepository
from app.printing.infrastructure.stl_thumbnail_renderer import render_stl_thumbnails_in_worker
from app.printing.infrastructure.thumbnail_cache import ThumbnailCache
from app.printing.interface.chunk_routes import router as chunk_router
from app.printing.interface.dependencies import provide_chunk_directory
from app.printing.interface.file_routes import router as file_router
from app.printing.interface.history_routes import router as history_router
from app.printing.interface.print_routes import router as print_router


def printing_adapters() -> PrintingAdapters:
    return PrintingAdapters(
        chunk_store=DiskChunkStore,
        thumbnail_files=MoonrakerThumbnailFiles,
        read_file_start=read_file_start,
        render_stl_thumbnails=render_stl_thumbnails_in_worker,
        photo_files=DiskPhotoFiles,
    )


def build_chunk_reaper() -> Coroutine[Any, Any, None]:
    return run_chunk_reaper(provide_chunk_directory(), time.time)


def build_printer_state_poller(moonraker_client: PrinterStatusSource) -> Coroutine[Any, Any, None]:
    return poll_printer_state(moonraker_client=moonraker_client)


async def handle_klippy_ready(moonraker_client: Any, params: list[Any]) -> None:
    """Klipper reconnected — re-seed state immediately."""
    asyncio.create_task(moonraker_client._seed_initial_state())


def register_ws_handlers(tracker: PrinterStateTracker, moonraker_client: Any) -> None:
    moonraker_client.on("notify_status_update", tracker.handle_status_update)
    moonraker_client.on("notify_klippy_ready", partial(handle_klippy_ready, moonraker_client))


__all__ = [
    "InMemoryPrintJobRepository",
    "InMemoryPrintPhotoRepository",
    "PrinterStateTracker",
    "SqlitePrintDetailCounts",
    "SqlitePrintJobRepository",
    "SqlitePrintPhotoRepository",
    "ThumbnailCache",
    "build_chunk_reaper",
    "build_printer_state_poller",
    "chunk_router",
    "create_print_schema",
    "file_router",
    "history_router",
    "print_router",
    "printing_adapters",
    "register_ws_handlers",
]
