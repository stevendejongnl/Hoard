import json as _json
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict

from app.influx import InfluxClient
from app.platform.moonraker.client import MoonrakerClient
from app.printing.contracts import PrintJobRepository, PrintPhotoRepository
from app.projects.contracts import ProjectRepository
from app.routes.dependencies import (
    Cache,
    GcodeMetaReader,
    Influx,
    Moonraker,
    PhotosDirectory,
    PrintJobStore,
    PrintPhotoStore,
    ProjectStore,
    SpoolStore,
)
from app.spools.contracts import SpoolRepository, describe_print_spool, grams_of_job

router = APIRouter(tags=["prints"])

log = logging.getLogger(__name__)

_COST_FIELDS = ("avg_watts", "avg_eur_per_kwh", "cost_electricity", "cost_filament", "cost_total")

GcodeMetaFunction = Callable[[str], Awaitable[dict[str, Any]]]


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


def _is_single_path_part(value: str) -> bool:
    """A name that stays in its folder: no separator, no dot segment, no NUL."""
    return value not in ("", ".", "..") and not any(character in value for character in "/\\\0")


def _photos_dir(photos_root: Path, job_id: str) -> Path:
    """Return (and create) the photo directory for a job."""
    if not _is_single_path_part(job_id):
        raise HTTPException(422, "Invalid job id")
    photos_dir = photos_root / job_id
    photos_dir.mkdir(parents=True, exist_ok=True)
    return photos_dir


async def _read_job(moonraker: MoonrakerClient, job_id: str) -> dict[str, Any]:
    """The job of Moonraker; a printer that cannot be reached has no job."""
    try:
        return (await moonraker.get("/server/history/job", uid=job_id)).get("job", {})
    except Exception as exc:
        log.warning("prints: failed to fetch moonraker job %s: %s", job_id, exc)
        return {}


def _describe_job(job_id: str, job: dict[str, Any]) -> dict[str, Any]:
    end_timestamp = job.get("end_time", 0) or 0
    return {
        "job_id": job_id,
        "filename": job.get("filename", ""),
        "status": job.get("status", ""),
        "time": datetime.fromtimestamp(end_timestamp, tz=UTC).isoformat().replace("+00:00", "Z")
        if end_timestamp
        else None,
        "duration_s": job.get("print_duration", 0),
        "filament_g": grams_of_job(job),
        **dict.fromkeys(_COST_FIELDS),
        "spool": None,
    }


async def _get_job_stats(
    job: dict[str, Any], influx: InfluxClient, spools: SpoolRepository, job_id: str
) -> dict[str, Any]:
    """Stats for a single job from its Moonraker job + InfluxDB + SQLite."""
    record = _describe_job(job_id, job)
    end_timestamp = job.get("end_time", 0) or 0
    if end_timestamp and record["filename"]:
        cost = await influx.query_by_end_time(record["filename"], end_timestamp)
        for field in _COST_FIELDS:
            record[field] = cost.get(field) if cost else None
    print_spool = await spools.get_print_spool(job_id)
    if print_spool:
        record["spool"] = describe_print_spool(print_spool)
    return record


async def _lazy_load_gcode_meta(
    job: dict[str, Any],
    print_jobs: PrintJobRepository,
    read_gcode_meta: GcodeMetaFunction,
    job_id: str,
    job_row: dict[str, Any],
) -> None:
    """Read the gcode metadata of a print once and keep it with the print."""
    if job_row.get("gcode_meta"):
        return
    filename = job.get("filename", "")
    if not filename:
        return
    try:
        gcode_meta = await read_gcode_meta(filename)
        if gcode_meta is not None:
            await print_jobs.update_print_job(job_id, {"gcode_meta": _json.dumps(gcode_meta)})
            job_row["gcode_meta"] = gcode_meta
    except Exception as exc:
        log.debug("prints: lazy gcode_meta failed for %s: %s", job_id, exc)


async def _build_print_detail(
    moonraker: MoonrakerClient,
    influx: InfluxClient,
    print_jobs: PrintJobRepository,
    print_photos: PrintPhotoRepository,
    spools: SpoolRepository,
    projects: ProjectRepository,
    read_gcode_meta: GcodeMetaFunction,
    job_id: str,
) -> dict[str, Any]:
    job_row = await print_jobs.get_or_create_print_job(job_id)
    job = await _read_job(moonraker, job_id)
    await _lazy_load_gcode_meta(job, print_jobs, read_gcode_meta, job_id, job_row)
    stats = await _get_job_stats(job, influx, spools, job_id)
    photos = await print_photos.list_print_photos(job_id)
    project = await projects.get_project_for_job(job_id)
    return {
        **stats,
        **job_row,
        "photos": photos,
        "project": {"id": project["id"], "name": project["name"]} if project else None,
    }


@router.get("/api/prints/{job_id}")
async def get_print_detail(
    job_id: str,
    moonraker: Moonraker,
    influx: Influx,
    print_jobs: PrintJobStore,
    print_photos: PrintPhotoStore,
    spools: SpoolStore,
    projects: ProjectStore,
    cache: Cache,
    read_gcode_meta: GcodeMetaReader,
) -> PrintDetail:
    async def fetch_detail() -> dict[str, Any]:
        return await _build_print_detail(
            moonraker, influx, print_jobs, print_photos, spools, projects, read_gcode_meta, job_id
        )

    return PrintDetail.model_validate(await cache.get_or_set(f"print:{job_id}", fetch_detail, ttl=3600))


class PrintUpdate(BaseModel):
    notes: str | None = None
    settings: dict[str, str | None] | None = None


def _collect_print_changes(body: PrintUpdate) -> dict[str, Any]:
    changes = {key: value for key, value in body.model_dump().items() if value is not None}
    if "settings" in changes:
        changes["settings"] = _json.dumps(changes["settings"])
    return changes


@router.patch("/api/prints/{job_id}")
async def update_print(job_id: str, body: PrintUpdate, print_jobs: PrintJobStore, cache: Cache) -> PrintJobRecord:
    changes = _collect_print_changes(body)
    result = await print_jobs.update_print_job(job_id, changes)
    if changes:
        await cache.invalidate(f"print:{job_id}")
    return PrintJobRecord.model_validate(result)


@router.get("/api/prints/{job_id}/photos")
async def list_photos(job_id: str, print_photos: PrintPhotoStore) -> list[PrintPhoto]:
    return [PrintPhoto.model_validate(photo) for photo in await print_photos.list_print_photos(job_id)]


@router.post("/api/prints/{job_id}/photos")
async def upload_photo(
    job_id: str, file: UploadFile, print_photos: PrintPhotoStore, cache: Cache, photos_root: PhotosDirectory
) -> PrintPhoto:
    safe_name = Path(file.filename or "photo.jpg").name
    filename = f"{int(time.time())}_{safe_name}"
    (_photos_dir(photos_root, job_id) / filename).write_bytes(await file.read())
    result = await print_photos.add_print_photo(job_id, filename, source="upload")
    await cache.invalidate(f"print:{job_id}")
    return PrintPhoto.model_validate(result)


def _remove_photo_file(photos_root: Path, job_id: str, filename: str) -> None:
    """Remove the file of a photo from the disk (best-effort)."""
    try:
        file_path = _photos_dir(photos_root, job_id) / filename
        if file_path.exists():
            file_path.unlink()
    except Exception as exc:
        log.warning("prints: failed to delete photo file %s: %s", filename, exc)


@router.delete("/api/prints/{job_id}/photos/{photo_id}")
async def delete_photo(
    job_id: str, photo_id: int, print_photos: PrintPhotoStore, cache: Cache, photos_root: PhotosDirectory
) -> DeletedPhoto:
    photos = await print_photos.list_print_photos(job_id)
    photo = next((photo for photo in photos if photo["id"] == photo_id), None)
    if not photo:
        raise HTTPException(404, "Photo not found")
    _remove_photo_file(photos_root, job_id, photo["filename"])
    await print_photos.delete_print_photo(photo_id)
    await cache.invalidate(f"print:{job_id}")
    return DeletedPhoto(deleted=photo_id)


@router.get("/api/photos/{job_id}/{filename}")
async def serve_photo(job_id: str, filename: str, photos_root: PhotosDirectory) -> FileResponse:
    if not (_is_single_path_part(job_id) and _is_single_path_part(filename)):
        raise HTTPException(404, "Photo not found")
    file_path = photos_root / job_id / filename
    if not file_path.exists():
        raise HTTPException(404, "Photo not found")
    return FileResponse(str(file_path))
