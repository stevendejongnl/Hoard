from typing import Any

from fastapi import APIRouter, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.printing.application.chunked_upload import Chunk, PartialUpload, discard_upload, receive_chunk
from app.printing.domain.chunked_upload import RefusedUploadError, UploadTooLargeError
from app.printing.domain.printer_failures import AssembledUploadFailedError
from app.printing.interface.dependencies import ChunkLimits, Chunks
from app.routes.dependencies import Moonraker
from app.routes.error_response import ASSEMBLED_UPLOAD_FAILED, PRINTER_FAILURE_RESPONSES, hide_failure

router = APIRouter(prefix="/api/files/chunks", tags=["chunks"])


class ChunkUploadResult(BaseModel):
    """`partial` with the chunks that are here, or `complete` with the answer of the printer."""

    status: str
    received: int | None = None
    total: int | None = None
    filename: str | None = None
    result: Any = None


class CancelledUpload(BaseModel):
    cancelled: str


@router.post("/upload", responses=PRINTER_FAILURE_RESPONSES, response_model_exclude_none=True)
async def upload_chunk(
    file: UploadFile,
    moonraker: Moonraker,
    store: Chunks,
    limits: ChunkLimits,
    upload_id: str = Form(...),
    filename: str = Form(...),
    chunk_index: int = Form(...),
    total_chunks: int = Form(...),
) -> ChunkUploadResult:
    chunk = Chunk(upload_id, filename, chunk_index, total_chunks, file.read)
    try:
        outcome = await receive_chunk(moonraker, store, limits, chunk)
        if isinstance(outcome, PartialUpload):
            return ChunkUploadResult(status="partial", received=outcome.received, total=outcome.total)
        return ChunkUploadResult(status="complete", filename=outcome.filename, result=outcome.result)
    except RefusedUploadError as exc:
        raise HTTPException(400, str(exc)) from exc
    except UploadTooLargeError as exc:
        raise HTTPException(413, str(exc)) from exc
    except AssembledUploadFailedError as exc:
        raise hide_failure(exc.cause, ASSEMBLED_UPLOAD_FAILED) from exc


@router.delete("/cancel/{upload_id}")
async def cancel_upload(upload_id: str, store: Chunks) -> CancelledUpload:
    try:
        discard_upload(store, upload_id)
    except RefusedUploadError as exc:
        raise HTTPException(400, str(exc)) from exc
    return CancelledUpload(cancelled=upload_id)
