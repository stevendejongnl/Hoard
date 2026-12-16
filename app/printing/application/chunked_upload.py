"""Takes the parts of an upload and sends the whole file to the printer when they are all here."""

import asyncio
import logging
import weakref
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.printing.application.ports import ChunkStore, PrinterFiles
from app.printing.domain.chunked_upload import (
    UploadTooLargeError,
    check_chunk_position,
    check_chunk_size,
    check_total_size,
    require_safe_filename,
)
from app.printing.domain.printer_failures import AssembledUploadFailedError
from app.printing.domain.upload_limits import UploadLimits

log = logging.getLogger(__name__)

upload_locks: weakref.WeakValueDictionary[str, asyncio.Lock] = weakref.WeakValueDictionary()

ChunkReader = Callable[[int], Awaitable[bytes]]


@dataclass(frozen=True)
class Chunk:
    """One part of an upload, as the client describes it; `read` gives at most the asked number of bytes."""

    upload_id: str
    filename: str
    index: int
    total: int
    read: ChunkReader


@dataclass(frozen=True)
class PartialUpload:
    received: int
    total: int


@dataclass(frozen=True)
class CompletedUpload:
    filename: str
    result: Any


def find_upload_lock(upload_id: str) -> asyncio.Lock:
    """One lock per upload, so two chunks of the same upload never assemble the file twice."""
    lock = upload_locks.get(upload_id)
    if lock is None:
        lock = asyncio.Lock()
        upload_locks[upload_id] = lock
    return lock


async def store_chunk(store: ChunkStore, folder: Path, chunk: Chunk, limits: UploadLimits) -> int:
    """Write a chunk into the upload folder; the size cap is enforced before anything is written."""
    content = await chunk.read(limits.max_chunk_bytes + 1)
    try:
        check_chunk_size(len(content), limits)
    except UploadTooLargeError:
        store.remove(folder)
        raise
    store.write_chunk(folder, chunk.index, content)
    return len(content)


def require_allowed_total(store: ChunkStore, folder: Path, received: list[Path], limits: UploadLimits) -> None:
    if not limits.total_bytes:
        return
    try:
        check_total_size(store.total_size(received), limits)
    except UploadTooLargeError:
        store.remove(folder)
        raise


async def forward_assembled_upload(
    printer: PrinterFiles, store: ChunkStore, folder: Path, received: list[Path], safe_name: str
) -> CompletedUpload:
    try:
        assembled, size = store.assemble(folder, received)
        with assembled:
            result = await printer.upload_file(safe_name, assembled)
        log.info("assembled and uploaded %s (%d bytes)", safe_name, size)
        return CompletedUpload(safe_name, result)
    except Exception as exc:
        raise AssembledUploadFailedError(exc) from exc
    finally:
        store.remove(folder)


async def receive_chunk(
    printer: PrinterFiles, store: ChunkStore, limits: UploadLimits, chunk: Chunk
) -> PartialUpload | CompletedUpload:
    safe_name = require_safe_filename(chunk.filename)
    check_chunk_position(chunk.index, chunk.total, limits)
    folder = store.find_upload(chunk.upload_id)
    async with find_upload_lock(chunk.upload_id):
        store.create(folder)
        size = await store_chunk(store, folder, chunk, limits)
        log.info(
            "chunk %d/%d for %s (upload_id=%s, %d bytes)",
            chunk.index + 1,
            chunk.total,
            safe_name,
            chunk.upload_id,
            size,
        )
        received = store.list_expected_chunks(folder, chunk.total)
        require_allowed_total(store, folder, received, limits)
        if len(received) < chunk.total:
            return PartialUpload(len(received), chunk.total)
        return await forward_assembled_upload(printer, store, folder, received, safe_name)


def discard_upload(store: ChunkStore, upload_id: str) -> None:
    store.remove(store.find_upload(upload_id))
