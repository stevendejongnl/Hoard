"""The providers of the file routes. A test replaces one in `app.dependency_overrides` with a fake."""

import tempfile
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request

from app.bootstrap.settings import Settings
from app.printing.application.ports import ChunkStore, PrintingAdapters, ThumbnailStore
from app.printing.domain.upload_limits import UploadLimits
from app.routes.dependencies import provide_settings

CHUNK_DIRECTORY = Path(tempfile.gettempdir()) / "printer_chunks"


def provide_chunk_directory() -> Path:
    return CHUNK_DIRECTORY


def provide_upload_limits(app_settings: Settings = Depends(provide_settings)) -> UploadLimits:
    return UploadLimits.from_settings(app_settings)


def provide_thumbnail_cache(request: Request) -> ThumbnailStore:
    return request.app.state.thumbnail_cache


def provide_printing_adapters(request: Request) -> PrintingAdapters:
    return request.app.state.printing_adapters


Adapters = Annotated[PrintingAdapters, Depends(provide_printing_adapters)]


def provide_chunk_store(adapters: Adapters, directory: Annotated[Path, Depends(provide_chunk_directory)]) -> ChunkStore:
    return adapters.chunk_store(directory)


Chunks = Annotated[ChunkStore, Depends(provide_chunk_store)]
ChunkLimits = Annotated[UploadLimits, Depends(provide_upload_limits)]
Thumbnails = Annotated[ThumbnailStore, Depends(provide_thumbnail_cache)]
