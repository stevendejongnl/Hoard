from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import FileResponse

from app.projects.interface.dependencies import Projects
from app.projects.interface.error_mapping import project_errors
from app.projects.interface.schemas import (
    CoverSet,
    FileAdd,
    FileImport,
    LinkAdd,
    PrintLink,
    ProjectCreate,
    ProjectUpdate,
)
from app.routes.error_response import PRINTER_FAILURE_RESPONSES

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("")
async def list_projects(projects: Projects) -> list[dict[str, Any]]:
    return await projects.list_projects()


@router.post("", status_code=201)
async def create_project(body: ProjectCreate, projects: Projects) -> dict[str, Any]:
    return await projects.create_project(body.name)


@router.get("/{project_id}")
async def get_project(project_id: int, projects: Projects) -> dict[str, Any]:
    with project_errors():
        return await projects.get_project(project_id)


@router.patch("/{project_id}")
async def update_project(project_id: int, body: ProjectUpdate, projects: Projects) -> dict[str, Any]:
    with project_errors():
        return await projects.update_project(project_id, body.name, body.notes, "notes" in body.model_fields_set)


@router.delete("/{project_id}", status_code=204)
async def delete_project(project_id: int, projects: Projects) -> None:
    with project_errors():
        await projects.delete_project(project_id)


@router.post("/{project_id}/files", status_code=201)
async def add_file(project_id: int, body: FileAdd, projects: Projects) -> dict[str, Any]:
    with project_errors():
        return await projects.add_file(project_id, body.type, body.filename, body.label)


@router.post("/{project_id}/files/upload", status_code=201)
async def upload_file(
    project_id: int,
    projects: Projects,
    label: str | None = None,
    file: UploadFile = File(...),
) -> dict[str, Any]:
    with project_errors():
        return await projects.upload_file(project_id, await file.read(), file.filename, label)


@router.post("/{project_id}/files/import", status_code=201, responses=PRINTER_FAILURE_RESPONSES)
async def import_printer_file(project_id: int, body: FileImport, projects: Projects) -> dict[str, Any]:
    """Copy a file from the printer's gcodes folder (a source 3MF, an image) into the project, so it can be downloaded."""
    with project_errors():
        return await projects.import_printer_file(project_id, body.filename, body.label)


@router.put("/{project_id}/cover")
async def set_project_cover(project_id: int, body: CoverSet, projects: Projects) -> dict[str, Any]:
    """Set the cover from an image file on the printer, or from the address of an image such as a print photo."""
    with project_errors():
        return await projects.set_cover(project_id, body.url, body.filename)


@router.get("/{project_id}/cover")
async def serve_project_cover(project_id: int, projects: Projects) -> Any:
    with project_errors():
        return FileResponse(projects.find_cover(project_id))


@router.delete("/{project_id}/cover", status_code=204)
async def clear_project_cover(project_id: int, projects: Projects) -> None:
    with project_errors():
        await projects.clear_cover(project_id)


@router.delete("/{project_id}/files/{file_id}", status_code=204)
async def delete_file(project_id: int, file_id: int, projects: Projects) -> None:
    with project_errors():
        await projects.delete_file(project_id, file_id)


@router.post("/{project_id}/links", status_code=201)
async def add_link(project_id: int, body: LinkAdd, projects: Projects) -> dict[str, Any]:
    with project_errors():
        return await projects.add_link(project_id, body.url, body.label)


@router.delete("/{project_id}/links/{link_id}", status_code=204)
async def delete_link(project_id: int, link_id: int, projects: Projects) -> None:
    with project_errors():
        await projects.delete_link(project_id, link_id)


@router.post("/{project_id}/prints", status_code=201)
async def link_print(project_id: int, body: PrintLink, projects: Projects) -> dict[str, Any]:
    with project_errors():
        return await projects.link_print(project_id, body.job_id, body.project_file_id)


@router.patch("/{project_id}/prints/{job_id}/refresh", status_code=200, responses=PRINTER_FAILURE_RESPONSES)
async def refresh_print_stats(project_id: int, job_id: str, projects: Projects) -> dict[str, Any]:
    """Re-fetch duration/filament/cost from Moonraker+InfluxDB for an already-linked print."""
    with project_errors():
        return await projects.refresh_print_stats(project_id, job_id)


@router.delete("/{project_id}/prints/{job_id}", status_code=204)
async def unlink_print(project_id: int, job_id: str, projects: Projects) -> None:
    with project_errors():
        await projects.unlink_print(project_id, job_id)


@router.get("/{project_id}/files/{file_id}/download")
async def download_file(project_id: int, file_id: int, projects: Projects) -> Any:
    with project_errors():
        path = await projects.find_download(project_id, file_id)
    return FileResponse(path, filename=Path(path).name)
