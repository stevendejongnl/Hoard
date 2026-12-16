"""The use cases of the projects: the files, the cover, the links, the prints and the cache around them."""

import hashlib
from pathlib import Path
from typing import Any

from app.projects.application.ports import (
    PROJECT_DETAIL_SECONDS,
    PROJECT_LIST_KEY,
    CostLookup,
    JobReader,
    LinkEnricher,
    PrinterFiles,
    ProjectRepository,
    UploadStore,
)
from app.projects.domain.changes import collect_project_changes
from app.projects.domain.errors import (
    FileDownloadFailedError,
    NoProjectCoverError,
    PrintNotLinkedError,
    PrintReadFailedError,
    ProjectFileMissingError,
    ProjectFileNotFoundError,
    ProjectLinkNotFoundError,
    ProjectNotFoundError,
    ProjectPrintNotFoundError,
)
from app.projects.domain.files import (
    cover_url,
    file_type_of,
    is_stored_on_disk,
    require_cover_image,
    require_importable,
)
from app.projects.domain.print_stats import PrintStats, first_cost_of_file
from app.shared.application.ports import BackgroundSpawner, Cache
from app.spools.contracts import grams_of_job

COST_HISTORY_ROWS = 500


def project_key(project_id: int) -> str:
    return f"project:{project_id}"


class ProjectService:
    def __init__(
        self,
        projects: ProjectRepository,
        cache: Cache,
        uploads: UploadStore,
        printer_files: PrinterFiles,
        jobs: JobReader,
        costs: CostLookup,
        enrich_link: LinkEnricher,
        spawn: BackgroundSpawner,
    ) -> None:
        self.projects = projects
        self.cache = cache
        self.uploads = uploads
        self.printer_files = printer_files
        self.jobs = jobs
        self.costs = costs
        self.enrich_link = enrich_link
        self.spawn = spawn

    async def list_projects(self) -> list[dict[str, Any]]:
        return await self.cache.get_or_set(PROJECT_LIST_KEY, self.projects.list_projects, PROJECT_DETAIL_SECONDS)

    async def get_project(self, project_id: int) -> dict[str, Any]:
        async def fetch_project() -> dict[str, Any]:
            return await self.require_project(project_id)

        return await self.cache.get_or_set(project_key(project_id), fetch_project, PROJECT_DETAIL_SECONDS)

    async def create_project(self, name: str) -> dict[str, Any]:
        project = await self.projects.create_project(name)
        await self.cache.invalidate(PROJECT_LIST_KEY)
        return project

    async def update_project(
        self, project_id: int, name: str | None, notes: str | None, notes_given: bool
    ) -> dict[str, Any]:
        changes = collect_project_changes(name, notes, notes_given)
        project = await self.projects.update_project(project_id, changes)
        if not project:
            raise ProjectNotFoundError
        await self.forget_project(project_id)
        return project

    async def delete_project(self, project_id: int) -> None:
        project = await self.require_project(project_id)
        for project_file in project.get("files", []):
            self.remove_stored_file(project_file)
        self.uploads.remove_covers(project_id)
        await self.projects.delete_project(project_id)
        await self.forget_project(project_id)

    async def add_file(self, project_id: int, file_type: str, filename: str, label: str | None) -> dict[str, Any]:
        await self.require_project(project_id)
        return await self.store_file(project_id, file_type, filename, label)

    async def upload_file(
        self, project_id: int, contents: bytes, original_name: str | None, label: str | None
    ) -> dict[str, Any]:
        await self.require_project(project_id)
        stored_path = self.uploads.save_upload(contents, original_name)
        return await self.store_file(project_id, file_type_of(original_name or ""), stored_path, label or original_name)

    async def import_printer_file(self, project_id: int, filename: str, label: str | None) -> dict[str, Any]:
        await self.require_project(project_id)
        extension = file_type_of(filename)
        require_importable(extension)
        contents = await self.download_from_printer(filename)
        stored_path = self.uploads.save_upload(contents, Path(filename).name)
        return await self.store_file(project_id, extension, stored_path, label or filename)

    async def set_cover(self, project_id: int, url: str | None, filename: str | None) -> dict[str, Any]:
        await self.require_project(project_id)
        if url is not None:
            self.uploads.remove_covers(project_id)
            address = url
        else:
            address = await self.store_cover_from_printer(project_id, filename or "")
        await self.projects.set_project_cover(project_id, address, None)
        await self.forget_project(project_id)
        return await self.require_project(project_id)

    def find_cover(self, project_id: int) -> str:
        cover = self.uploads.find_cover(project_id)
        if cover is None:
            raise NoProjectCoverError
        return cover

    async def clear_cover(self, project_id: int) -> None:
        await self.require_project(project_id)
        self.uploads.remove_covers(project_id)
        await self.projects.set_project_cover(project_id, None, None)
        await self.forget_project(project_id)

    async def delete_file(self, project_id: int, file_id: int) -> None:
        project_file = await self.require_file_of_project(project_id, file_id)
        self.remove_stored_file(project_file)
        await self.projects.delete_project_file(file_id)
        await self.forget_project(project_id)

    async def find_download(self, project_id: int, file_id: int) -> str:
        project_file = await self.require_file_of_project(project_id, file_id)
        if not is_stored_on_disk(project_file["type"]):
            raise ProjectFileNotFoundError
        if not self.uploads.stored_file_exists(project_file["filename"]):
            raise ProjectFileMissingError
        return project_file["filename"]

    async def add_link(self, project_id: int, url: str, label: str | None) -> dict[str, Any]:
        await self.require_project(project_id)
        link = await self.projects.add_project_link(project_id, url, label)
        self.spawn("link enrichment", self.enrich_link(project_id, link["id"], url))
        await self.forget_project(project_id)
        return link

    async def delete_link(self, project_id: int, link_id: int) -> None:
        project = await self.require_project(project_id)
        if not await self.projects.delete_project_link(project_id, link_id):
            raise ProjectLinkNotFoundError
        if project.get("cover_link_id") == link_id:
            await self.projects.set_project_cover(project_id, None, None)
        await self.forget_project(project_id)

    async def link_print(self, project_id: int, job_id: str, project_file_id: int | None) -> dict[str, Any]:
        await self.require_project(project_id)
        stats = await self.read_print_stats(job_id)
        linked = await self.projects.add_project_print(
            project_id, project_file_id, job_id, stats.duration_s, stats.filament_g, stats.cost_total
        )
        await self.forget_project(project_id, f"print:{job_id}")
        return linked

    async def refresh_print_stats(self, project_id: int, job_id: str) -> dict[str, Any]:
        if not await self.projects.is_print_linked_to_project(project_id, job_id):
            raise PrintNotLinkedError
        stats = await self.read_job_stats(job_id)
        await self.projects.update_project_print_stats(
            project_id, job_id, stats.duration_s, stats.filament_g, stats.cost_total
        )
        await self.forget_project(project_id)
        return {
            "job_id": job_id,
            "duration_s": stats.duration_s,
            "filament_g": stats.filament_g,
            "cost_total": stats.cost_total,
        }

    async def unlink_print(self, project_id: int, job_id: str) -> None:
        if not await self.projects.delete_project_print(project_id, job_id):
            raise ProjectPrintNotFoundError
        await self.forget_project(project_id, f"print:{job_id}")

    async def require_project(self, project_id: int) -> dict[str, Any]:
        project = await self.projects.get_project(project_id)
        if not project:
            raise ProjectNotFoundError
        return project

    async def require_file_of_project(self, project_id: int, file_id: int) -> dict[str, Any]:
        project_file = await self.projects.get_project_file(file_id)
        if not project_file or project_file["project_id"] != project_id:
            raise ProjectFileNotFoundError
        return project_file

    async def forget_project(self, project_id: int, *extra_keys: str) -> None:
        await self.cache.invalidate(PROJECT_LIST_KEY, project_key(project_id), *extra_keys)

    async def store_file(self, project_id: int, file_type: str, filename: str, label: str | None) -> dict[str, Any]:
        added = await self.projects.add_project_file(project_id, file_type, filename, label)
        await self.forget_project(project_id)
        return added

    def remove_stored_file(self, project_file: dict[str, Any]) -> None:
        """Delete the file of a project file from the disk; the gcode of a project lives on the printer."""
        if is_stored_on_disk(project_file["type"]):
            self.uploads.remove_stored_file(project_file["filename"])

    async def download_from_printer(self, filename: str) -> bytes:
        try:
            return await self.printer_files.download_file(filename)
        except Exception as exc:
            raise FileDownloadFailedError(exc) from exc

    async def store_cover_from_printer(self, project_id: int, filename: str) -> str:
        """Keep a copy of the printer image as the cover of the project and return the address it is served at."""
        require_cover_image(filename)
        contents = await self.download_from_printer(filename)
        version = hashlib.sha1(contents).hexdigest()[:8]
        self.uploads.save_cover(project_id, version, Path(filename).suffix, contents)
        return cover_url(project_id, version)

    async def find_cost(self, filename: str, end_time: float | None) -> float | None:
        """Cost of a print: by the end time of its file first, else the first row of that file name."""
        if end_time and filename:
            cost = await self.costs.cost_at_end_time(filename, float(end_time))
            if cost is not None:
                return cost
        if not filename:
            return None
        return first_cost_of_file(await self.costs.recent_prints(COST_HISTORY_ROWS), filename)

    async def read_print_stats(self, job_id: str) -> PrintStats:
        """Duration, filament and cost of a job; what could not be read stays empty."""
        stats = PrintStats()
        try:
            job = await self.jobs.read_job(job_id)
            stats.duration_s = job.get("print_duration")
            stats.filament_g = grams_of_job(job)
            stats.cost_total = await self.find_cost(job.get("filename", ""), job.get("end_time"))
        except Exception:
            pass
        return stats

    async def read_job_stats(self, job_id: str) -> PrintStats:
        """Duration, filament and cost of a job; any failure of the printer or the cost store is raised."""
        try:
            job = await self.jobs.read_job(job_id)
            return PrintStats(
                duration_s=job.get("print_duration"),
                filament_g=grams_of_job(job),
                cost_total=await self.find_cost(job.get("filename", ""), job.get("end_time")),
            )
        except Exception as exc:
            raise PrintReadFailedError(exc) from exc
