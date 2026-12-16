"""What the project use cases need from the outside, in the words of the projects context."""

from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

PROJECT_LIST_KEY = "projects:list"
PROJECT_DETAIL_SECONDS = 300


class ProjectRepository(Protocol):
    async def list_projects(self) -> list[dict[str, Any]]: ...

    async def search_projects(self, query: str, limit: int) -> list[dict[str, Any]]: ...

    async def get_project(self, project_id: int) -> dict[str, Any] | None: ...

    async def create_project(self, name: str) -> dict[str, Any]: ...

    async def update_project(self, project_id: int, data: dict[str, Any]) -> dict[str, Any] | None: ...

    async def delete_project(self, project_id: int) -> None: ...

    async def set_project_cover(self, project_id: int, cover_url: str | None, cover_link_id: int | None) -> None: ...

    async def add_project_file(
        self, project_id: int, file_type: str, filename: str, label: str | None
    ) -> dict[str, Any]: ...

    async def get_project_file(self, file_id: int) -> dict[str, Any] | None: ...

    async def delete_project_file(self, file_id: int) -> None: ...

    async def add_project_link(self, project_id: int, url: str, label: str | None) -> dict[str, Any]: ...

    async def delete_project_link(self, project_id: int, link_id: int) -> bool: ...

    async def list_unenriched_links(self) -> list[dict[str, Any]]: ...

    async def set_link_meta(self, link_id: int, meta: dict[str, Any]) -> None: ...

    async def add_project_print(
        self,
        project_id: int,
        project_file_id: int | None,
        job_id: str,
        duration_s: float | None,
        filament_g: float | None,
        cost_total: float | None,
    ) -> dict[str, Any]: ...

    async def is_print_linked_to_project(self, project_id: int, job_id: str) -> bool: ...

    async def update_project_print_stats(
        self, project_id: int, job_id: str, duration_s: float | None, filament_g: float | None, cost_total: float | None
    ) -> None: ...

    async def delete_project_print(self, project_id: int, job_id: str) -> bool: ...

    async def refresh_project_prints_stats(
        self, job_id: str, duration_s: float | None, filament_g: float | None, cost_total: float | None
    ) -> None: ...

    async def get_project_for_job(self, job_id: str) -> dict[str, Any] | None: ...


class ProjectCache(Protocol):
    async def get_or_set(self, key: str, fetch: Callable[[], Awaitable[Any]], ttl: int) -> Any: ...

    async def invalidate(self, *keys: str) -> None: ...


BackgroundSpawner = Callable[[str, Coroutine[Any, Any, Any]], object]


class UploadStore(Protocol):
    """The uploads folder: the files of a project and the covers of the projects."""

    def save_upload(self, contents: bytes, original_name: str | None) -> str: ...

    def remove_stored_file(self, path: str) -> None: ...

    def stored_file_exists(self, path: str) -> bool: ...

    def save_cover(self, project_id: int, version: str, extension: str, contents: bytes) -> None:
        """Keep the contents as the cover of the project; an older cover of the project goes."""
        ...

    def remove_covers(self, project_id: int) -> None: ...

    def find_cover(self, project_id: int) -> str | None: ...


class PrinterFiles(Protocol):
    async def download_file(self, filename: str) -> bytes: ...


class JobReader(Protocol):
    async def read_job(self, job_id: str) -> dict[str, Any]: ...


class CostLookup(Protocol):
    async def cost_at_end_time(self, filename: str, end_time: float) -> float | None: ...

    async def recent_prints(self, limit: int) -> list[dict[str, Any]]: ...


LinkEnricher = Callable[[int, int, str], Coroutine[Any, Any, Any]]


@dataclass(frozen=True)
class ProjectAdapters:
    """How to build each outside port of the project service from the collaborator it reads."""

    uploads: Callable[[Path], UploadStore]
    printer_files: Callable[[Any], PrinterFiles]
    jobs: Callable[[Any], JobReader]
    costs: Callable[[Any], CostLookup]
