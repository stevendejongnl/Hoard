from typing import Any

from fastapi import APIRouter, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict

from app.control.composition import explain_failure
from app.printing.application.printer_files import add_stl_thumbnails, list_newest_first, put_gcode_text
from app.printing.application.thumbnails import fetch_printer_thumbnail, read_gcode_thumbnail
from app.printing.domain.gcode_upload import ChecksumMismatchError
from app.printing.domain.printer_failures import (
    FileDownloadFailedError,
    GcodeDownloadFailedError,
    PrinterFileMissingError,
    ReuploadFailedError,
    ThumbnailRenderFailedError,
)
from app.printing.domain.thumbnail import ThumbnailNotFoundError, guess_media_type
from app.printing.interface.dependencies import Adapters, Thumbnails
from app.printing.interface.gcode_upload import GcodeUploadRequest
from app.routes.dependencies import Moonraker, PrinterClientFactory
from app.routes.error_response import (
    FILE_DOWNLOAD_FAILED,
    GCODE_DOWNLOAD_FAILED,
    LIST_FILES_FAILED,
    METADATA_FAILED,
    PRINTER_FAILURE_RESPONSES,
    REUPLOAD_FAILED,
    THUMBNAIL_FAILED,
    UPLOAD_FAILED,
    hide_failure,
)

router = APIRouter(prefix="/api/files", tags=["files"])

_CACHE_HEADERS = {"Cache-Control": "public, max-age=3600"}


class PrinterUploadResult(BaseModel):
    """What the printer says about a file it accepted."""

    model_config = ConfigDict(extra="allow")


class InjectionResult(BaseModel):
    status: str
    filename: str


@router.delete("/thumbnail/cache")
async def clear_thumbnail_cache(thumbnail_cache: Thumbnails, filename: str | None = None) -> dict:
    """Clear thumbnail cache. Pass ?filename= to clear one entry, omit to clear all."""
    if filename:
        thumbnail_cache.forget(filename)
        return {"cleared": filename}
    thumbnail_cache.forget_all()
    return {"cleared": "all"}


@router.get("", responses=PRINTER_FAILURE_RESPONSES)
async def list_files(moonraker: Moonraker) -> list[dict[str, Any]]:
    try:
        return await list_newest_first(moonraker)
    except Exception as exc:
        raise hide_failure(exc, LIST_FILES_FAILED) from exc


@router.get("/metadata", responses=PRINTER_FAILURE_RESPONSES)
async def file_metadata(filename: str, moonraker: Moonraker) -> dict[str, Any]:
    try:
        return await moonraker.get_file_metadata(filename)
    except Exception as exc:
        raise hide_failure(exc, METADATA_FAILED) from exc


def respond_with_image(image: bytes, media_type: str = "image/png") -> Response:
    return Response(content=image, media_type=media_type, headers=_CACHE_HEADERS)


@router.get("/thumbnail", responses=PRINTER_FAILURE_RESPONSES)
async def file_thumbnail(
    filename: str,
    moonraker: Moonraker,
    thumbnail_cache: Thumbnails,
    create_client: PrinterClientFactory,
    adapters: Adapters,
) -> Response:
    cached = thumbnail_cache.find(filename)
    if cached and cached.image is None:
        raise HTTPException(404, "No thumbnails")
    if cached and cached.image is not None:
        return respond_with_image(cached.image)
    try:
        thumbnail_files = adapters.thumbnail_files(create_client, moonraker.base_url)
        thumbnail = await fetch_printer_thumbnail(moonraker, thumbnail_files, thumbnail_cache, filename)
    except ThumbnailNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:
        raise hide_failure(exc, THUMBNAIL_FAILED) from exc
    return respond_with_image(thumbnail.image, thumbnail.media_type)


@router.get("/thumbnail/from-gcode", responses=PRINTER_FAILURE_RESPONSES)
async def thumbnail_from_gcode(
    filename: str,
    moonraker: Moonraker,
    thumbnail_cache: Thumbnails,
    create_client: PrinterClientFactory,
    adapters: Adapters,
) -> Response:
    """Return best thumbnail: Moonraker .thumbs/ (3D) → embedded → toolpath render."""
    cached = thumbnail_cache.find(filename)
    if cached:
        if cached.image is None:
            raise HTTPException(404, "No thumbnail available")
        return respond_with_image(cached.image, guess_media_type(cached.image))
    thumbnail_files = adapters.thumbnail_files(create_client, moonraker.base_url)
    try:
        image, failed = await read_gcode_thumbnail(
            moonraker, thumbnail_files, adapters.read_file_start, thumbnail_cache, filename
        )
    except PrinterFileMissingError as exc:
        raise HTTPException(404, "File not found on printer") from exc
    except FileDownloadFailedError as exc:
        raise hide_failure(exc.cause, FILE_DOWNLOAD_FAILED) from exc
    if image:
        thumbnail_cache.store(filename, image)
        return respond_with_image(image, guess_media_type(image))
    if failed:
        raise HTTPException(502, "The printer did not give a thumbnail: try again")
    thumbnail_cache.store(filename, None)
    raise HTTPException(404, "No thumbnail available")


@router.post("/thumbnail/inject", responses=PRINTER_FAILURE_RESPONSES)
async def inject_thumbnail(
    stl_file: UploadFile,
    moonraker: Moonraker,
    adapters: Adapters,
    gcode_filename: str = Form(...),
) -> InjectionResult:
    stl_bytes = await stl_file.read()
    try:
        await add_stl_thumbnails(moonraker, adapters.render_stl_thumbnails, stl_bytes, gcode_filename)
    except GcodeDownloadFailedError as exc:
        raise hide_failure(exc.cause, GCODE_DOWNLOAD_FAILED) from exc
    except ThumbnailRenderFailedError as exc:
        raise HTTPException(422, f"STL render failed: {exc.cause}") from exc
    except ReuploadFailedError as exc:
        raise hide_failure(exc.cause, REUPLOAD_FAILED) from exc
    return InjectionResult(status="ok", filename=gcode_filename)


@router.post(
    "/gcode",
    status_code=201,
    responses=PRINTER_FAILURE_RESPONSES,
    summary=(
        "Put G-code on the printer. Send the file name and the whole text; no print is started. "
        "Pass expected_sha256, the SHA-256 of the original file worked out on the client, "
        "and nothing is uploaded when the text that arrived differs"
    ),
)
async def upload_gcode(request: GcodeUploadRequest, moonraker: Moonraker) -> dict[str, Any]:
    try:
        return await put_gcode_text(moonraker, request.filename, request.content, request.expected_sha256)
    except ChecksumMismatchError as exc:
        raise HTTPException(
            422,
            f"The text arrived with SHA-256 {exc.received}, not {exc.expected}. Nothing was uploaded: send it again.",
        ) from exc
    except Exception as exc:
        raise await explain_failure(moonraker, exc) from exc


@router.post("/upload", status_code=201, responses=PRINTER_FAILURE_RESPONSES)
async def upload_file(file: UploadFile, moonraker: Moonraker) -> PrinterUploadResult:
    content = await file.read()
    try:
        return PrinterUploadResult.model_validate(await moonraker.upload_file(file.filename or "upload.gcode", content))
    except Exception as exc:
        raise hide_failure(exc, UPLOAD_FAILED) from exc
