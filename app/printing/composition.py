"""The one file of the printing context that sees all its layers.

The composition root builds the thumbnail cache and the adapters of the file routes, the app includes the chunk and
file routers and starts the reaper of abandoned uploads.
"""

import time
from collections.abc import Coroutine
from typing import Any

from app.printing.application.ports import PrintingAdapters
from app.printing.infrastructure.chunk_reaper import run_chunk_reaper
from app.printing.infrastructure.disk_chunk_store import DiskChunkStore
from app.printing.infrastructure.printer_gateway import MoonrakerThumbnailFiles, read_file_start
from app.printing.infrastructure.stl_thumbnail_renderer import render_stl_thumbnails_in_worker
from app.printing.infrastructure.thumbnail_cache import ThumbnailCache
from app.printing.interface.chunk_routes import router as chunk_router
from app.printing.interface.dependencies import provide_chunk_directory
from app.printing.interface.file_routes import router as file_router


def printing_adapters() -> PrintingAdapters:
    return PrintingAdapters(
        chunk_store=DiskChunkStore,
        thumbnail_files=MoonrakerThumbnailFiles,
        read_file_start=read_file_start,
        render_stl_thumbnails=render_stl_thumbnails_in_worker,
    )


def build_chunk_reaper() -> Coroutine[Any, Any, None]:
    return run_chunk_reaper(provide_chunk_directory(), time.time)


__all__ = [
    "ThumbnailCache",
    "build_chunk_reaper",
    "chunk_router",
    "file_router",
    "printing_adapters",
]
