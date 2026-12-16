from typing import Any

from fastapi import APIRouter, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict

from app.printing.interface.print_dependencies import Album, Details
from app.printing.interface.print_error_mapping import answer_print_errors

router = APIRouter(tags=["prints"])


class PrintPhoto(BaseModel):
    id: int
    job_id: str
    filename: str
    source: str
    captured_at: int


class PrintSpool(BaseModel):
    id: int | None = None
    brand: str | None = None
    material: str | None = None
    color: str | None = None
    color_hex: str | None = None


class PrintProject(BaseModel):
    id: int
    name: str


class PrintJobRecord(BaseModel):
    """What Hoard keeps of a print: the notes, the settings and the G-code metadata."""

    model_config = ConfigDict(extra="allow")

    job_id: str
    notes: str | None = None
    settings: dict[str, Any] | None = None
    gcode_meta: dict[str, Any] | None = None
    created_at: int
    end_time: int | None = None


class PrintDetail(PrintJobRecord):
    """A print with what the printer, the energy log and the spool say about it."""

    filename: str
    status: str
    time: str | None = None
    duration_s: float
    filament_g: float
    avg_watts: float | None = None
    avg_eur_per_kwh: float | None = None
    cost_electricity: float | None = None
    cost_filament: float | None = None
    cost_total: float | None = None
    spool: PrintSpool | None = None
    photos: list[PrintPhoto]
    project: PrintProject | None = None


class DeletedPhoto(BaseModel):
    deleted: int


@router.get("/api/prints/{job_id}")
async def get_print_detail(job_id: str, details: Details) -> PrintDetail:
    return PrintDetail.model_validate(await details.describe(job_id))


class PrintUpdate(BaseModel):
    notes: str | None = None
    settings: dict[str, str | None] | None = None


@router.patch("/api/prints/{job_id}")
async def update_print(job_id: str, body: PrintUpdate, details: Details) -> PrintJobRecord:
    return PrintJobRecord.model_validate(await details.update(job_id, body.model_dump()))


@router.get("/api/prints/{job_id}/photos")
async def list_photos(job_id: str, album: Album) -> list[PrintPhoto]:
    return [PrintPhoto.model_validate(photo) for photo in await album.list_photos(job_id)]


@router.post("/api/prints/{job_id}/photos")
async def upload_photo(job_id: str, file: UploadFile, album: Album) -> PrintPhoto:
    with answer_print_errors():
        result = await album.add(job_id, file.filename, file.read)
    return PrintPhoto.model_validate(result)


@router.delete("/api/prints/{job_id}/photos/{photo_id}")
async def delete_photo(job_id: str, photo_id: int, album: Album) -> DeletedPhoto:
    with answer_print_errors():
        await album.delete(job_id, photo_id)
    return DeletedPhoto(deleted=photo_id)


@router.get("/api/photos/{job_id}/{filename}")
async def serve_photo(job_id: str, filename: str, album: Album) -> FileResponse:
    with answer_print_errors():
        return FileResponse(str(album.find_file(job_id, filename)))
