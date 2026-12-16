import asyncio
import logging
import re
import shutil
import weakref
from pathlib import Path, PurePosixPath
from typing import Any

from fastapi import APIRouter, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.platform.moonraker.client import MoonrakerClient
from app.routes.dependencies import ChunkDirectory, ChunkLimits, Moonraker
from app.routes.error_response import ASSEMBLED_UPLOAD_FAILED, PRINTER_FAILURE_RESPONSES, hide_failure
from app.upload_limits import BYTES_PER_MEGABYTE, UploadLimits

router = APIRouter(prefix="/api/files/chunks", tags=["chunks"])

log = logging.getLogger(__name__)

ACCEPTED_SUFFIXES = (".gcode", ".g")


class ChunkUploadResult(BaseModel):
    """`partial` with the chunks that are here, or `complete` with the answer of the printer."""

    status: str
    received: int | None = None
    total: int | None = None
    filename: str | None = None
    result: Any = None


class CancelledUpload(BaseModel):
    cancelled: str


_UPLOAD_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")

_upload_locks: weakref.WeakValueDictionary[str, asyncio.Lock] = weakref.WeakValueDictionary()


def find_upload_directory(chunk_directory: Path, upload_id: str) -> Path:
    if not _UPLOAD_ID_RE.fullmatch(upload_id):
        raise HTTPException(400, "Invalid upload_id")
    upload_dir = (chunk_directory / upload_id).resolve()
    if chunk_directory.resolve() not in upload_dir.parents:
        raise HTTPException(400, "Invalid upload_id")
    return upload_dir


def _safe_filename(filename: str) -> str:
    safe = PurePosixPath(filename).name
    if safe != filename or "/" in filename or "\\" in filename or filename.startswith("."):
        raise HTTPException(400, "Invalid filename")
    if not safe.endswith(ACCEPTED_SUFFIXES):
        raise HTTPException(400, "Only .gcode and .g files are allowed")
    return safe


def _check_chunk_position(chunk_index: int, total_chunks: int, limits: UploadLimits) -> None:
    if total_chunks < 1 or total_chunks > limits.max_chunks:
        raise HTTPException(400, f"total_chunks must be 1-{limits.max_chunks}")
    if chunk_index < 0 or chunk_index >= total_chunks:
        raise HTTPException(400, "chunk_index out of range")


async def _store_chunk(file: UploadFile, upload_dir: Path, chunk_index: int, limits: UploadLimits) -> int:
    """Write a chunk into the upload folder; the size cap is enforced before anything is written."""
    content = await file.read(limits.max_chunk_bytes + 1)
    if len(content) > limits.max_chunk_bytes:
        shutil.rmtree(upload_dir, ignore_errors=True)
        raise HTTPException(413, f"Chunk exceeds {limits.max_chunk_bytes // BYTES_PER_MEGABYTE} MB limit")
    (upload_dir / f"chunk_{chunk_index:04d}").write_bytes(content)
    return len(content)


def _check_total_size(received: list[Path], upload_dir: Path, limits: UploadLimits) -> None:
    """With a limit set, the chunks that are here must add up to no more than it."""
    if not limits.total_bytes:
        return
    if sum(chunk_file.stat().st_size for chunk_file in received) > limits.total_bytes:
        shutil.rmtree(upload_dir, ignore_errors=True)
        raise HTTPException(413, f"Upload exceeds the limit of {limits.total_bytes // BYTES_PER_MEGABYTE} MB")


def _find_upload_lock(upload_id: str) -> asyncio.Lock:
    """One lock per upload, so two chunks of the same upload never assemble the file twice."""
    lock = _upload_locks.get(upload_id)
    if lock is None:
        lock = asyncio.Lock()
        _upload_locks[upload_id] = lock
    return lock


def _list_expected_chunks(upload_dir: Path, total_chunks: int) -> list[Path]:
    """The chunks that belong to this upload; chunks of an earlier upload with more chunks are left out."""
    expected = (upload_dir / f"chunk_{index:04d}" for index in range(total_chunks))
    return [chunk_file for chunk_file in expected if chunk_file.exists()]


def _assemble_chunks(received: list[Path], target: Path) -> int:
    """Stream-assemble the chunks into one file; return its size."""
    with target.open("wb") as out:
        for chunk_file in received:
            with chunk_file.open("rb") as chunk:
                shutil.copyfileobj(chunk, out)
    return target.stat().st_size


async def _forward_assembled_upload(
    moonraker: MoonrakerClient, upload_dir: Path, received: list[Path], safe_name: str
) -> ChunkUploadResult:
    try:
        assembled_path = upload_dir / "_assembled"
        size = _assemble_chunks(received, assembled_path)
        with assembled_path.open("rb") as assembled:
            result = await moonraker.upload_file(safe_name, assembled)
        log.info("assembled and uploaded %s (%d bytes)", safe_name, size)
        return ChunkUploadResult(status="complete", filename=safe_name, result=result)
    except Exception as exc:
        raise hide_failure(exc, ASSEMBLED_UPLOAD_FAILED) from exc
    finally:
        shutil.rmtree(upload_dir, ignore_errors=True)


@router.post("/upload", responses=PRINTER_FAILURE_RESPONSES, response_model_exclude_none=True)
async def upload_chunk(
    file: UploadFile,
    moonraker: Moonraker,
    chunk_directory: ChunkDirectory,
    limits: ChunkLimits,
    upload_id: str = Form(...),
    filename: str = Form(...),
    chunk_index: int = Form(...),
    total_chunks: int = Form(...),
) -> ChunkUploadResult:
    safe_name = _safe_filename(filename)
    _check_chunk_position(chunk_index, total_chunks, limits)
    upload_dir = find_upload_directory(chunk_directory, upload_id)
    async with _find_upload_lock(upload_id):
        upload_dir.mkdir(parents=True, exist_ok=True)
        size = await _store_chunk(file, upload_dir, chunk_index, limits)
        log.info(
            "chunk %d/%d for %s (upload_id=%s, %d bytes)", chunk_index + 1, total_chunks, safe_name, upload_id, size
        )
        received = _list_expected_chunks(upload_dir, total_chunks)
        _check_total_size(received, upload_dir, limits)
        if len(received) < total_chunks:
            return ChunkUploadResult(status="partial", received=len(received), total=total_chunks)
        return await _forward_assembled_upload(moonraker, upload_dir, received, safe_name)


@router.delete("/cancel/{upload_id}")
async def cancel_upload(upload_id: str, chunk_directory: ChunkDirectory) -> CancelledUpload:
    upload_dir = find_upload_directory(chunk_directory, upload_id)
    shutil.rmtree(upload_dir, ignore_errors=True)
    return CancelledUpload(cancelled=upload_id)
