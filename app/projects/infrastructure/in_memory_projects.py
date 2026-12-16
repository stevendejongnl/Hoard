"""The projects in memory: the same answers as the SQLite repository, without a file."""

import time
from collections.abc import Callable
from typing import Any

from app.projects.domain.print_stats import summarise_file_prints, summarise_prints
from app.projects.domain.projects import fresh_project


class InMemoryProjectRepository:
    def __init__(self, now: Callable[[], int] = lambda: int(time.time())) -> None:
        self.now = now
        self.projects: dict[int, dict[str, Any]] = {}
        self.files: dict[int, dict[str, Any]] = {}
        self.links: dict[int, dict[str, Any]] = {}
        self.prints: list[dict[str, Any]] = []
        self.last_ids = {"project": 0, "file": 0, "link": 0, "print": 0}

    def next_id(self, kind: str) -> int:
        self.last_ids[kind] += 1
        return self.last_ids[kind]

    def prints_of(self, project_id: int) -> list[dict[str, Any]]:
        return [row for row in self.prints if row["project_id"] == project_id]

    def with_totals(self, project: dict[str, Any]) -> dict[str, Any]:
        return {**project, **summarise_prints(self.prints_of(project["id"]))}

    def last_job_of(self, project_id: int) -> str | None:
        jobs = [row["job_id"] for row in self.prints_of(project_id)]
        return max(jobs) if jobs else None

    def with_last_job(self, project: dict[str, Any]) -> dict[str, Any]:
        return {**self.with_totals(project), "last_job_id": self.last_job_of(project["id"])}

    def in_listing_order(self, projects: list[dict[str, Any]]) -> list[dict[str, Any]]:
        newest_first = sorted(projects, key=lambda project: project["created_at"], reverse=True)
        with_job = [project for project in newest_first if project["last_job_id"] is not None]
        without_job = [project for project in newest_first if project["last_job_id"] is None]
        return [*sorted(with_job, key=lambda project: project["last_job_id"], reverse=True), *without_job]

    async def list_projects(self) -> list[dict[str, Any]]:
        return self.in_listing_order([self.with_last_job(project) for project in self.projects.values()])

    async def search_projects(self, query: str, limit: int) -> list[dict[str, Any]]:
        found = [project for project in self.projects.values() if self.matches(project, query.lower())]
        return self.in_listing_order([self.with_last_job(project) for project in found])[:limit]

    def matches(self, project: dict[str, Any], query: str) -> bool:
        return query in project["name"].lower() or query in (project["notes"] or "").lower()

    async def get_project(self, project_id: int) -> dict[str, Any] | None:
        project = self.projects.get(project_id)
        if project is None:
            return None
        return {
            **self.with_totals(project),
            "files": self.files_of(project_id),
            "links": [dict(link) for link in self.links.values() if link["project_id"] == project_id],
            "prints": [dict(row) for row in self.prints_of(project_id)],
        }

    def files_of(self, project_id: int) -> list[dict[str, Any]]:
        files = [file for file in self.files.values() if file["project_id"] == project_id]
        return [{**file, **summarise_file_prints(self.prints_with_file(file["id"]))} for file in files]

    def prints_with_file(self, file_id: int) -> list[dict[str, Any]]:
        return [row for row in self.prints if row["project_file_id"] == file_id]

    async def create_project(self, name: str) -> dict[str, Any]:
        project_id = self.next_id("project")
        project = {"id": project_id, "name": name, "notes": None, "created_at": self.now()}
        self.projects[project_id] = {**project, "cover_url": None, "cover_link_id": None}
        return fresh_project(project)

    async def update_project(self, project_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        project = self.projects.get(project_id)
        if project is not None:
            project.update(data)
        return await self.get_project(project_id)

    async def delete_project(self, project_id: int) -> None:
        self.projects.pop(project_id, None)
        self.files = {key: file for key, file in self.files.items() if file["project_id"] != project_id}
        self.links = {key: link for key, link in self.links.items() if link["project_id"] != project_id}
        self.prints = [row for row in self.prints if row["project_id"] != project_id]

    async def set_project_cover(self, project_id: int, cover_url: str | None, cover_link_id: int | None) -> None:
        project = self.projects.get(project_id)
        if project is not None:
            project.update(cover_url=cover_url, cover_link_id=cover_link_id)

    async def add_project_file(
        self, project_id: int, file_type: str, filename: str, label: str | None
    ) -> dict[str, Any]:
        file_id = self.next_id("file")
        file = {"id": file_id, "project_id": project_id, "type": file_type, "filename": filename, "label": label}
        self.files[file_id] = file
        return dict(file)

    async def get_project_file(self, file_id: int) -> dict[str, Any] | None:
        file = self.files.get(file_id)
        return dict(file) if file else None

    async def delete_project_file(self, file_id: int) -> None:
        self.files.pop(file_id, None)
        for row in self.prints_with_file(file_id):
            row["project_file_id"] = None

    async def add_project_link(self, project_id: int, url: str, label: str | None) -> dict[str, Any]:
        link_id = self.next_id("link")
        link = {"id": link_id, "project_id": project_id, "url": url, "label": label, "meta": None}
        self.links[link_id] = link
        return dict(link)

    async def delete_project_link(self, project_id: int, link_id: int) -> bool:
        link = self.links.get(link_id)
        if link is None or link["project_id"] != project_id:
            return False
        del self.links[link_id]
        return True

    async def list_unenriched_links(self) -> list[dict[str, Any]]:
        return [dict(link) for link in self.links.values() if link["meta"] is None]

    async def set_link_meta(self, link_id: int, meta: dict[str, Any]) -> None:
        link = self.links.get(link_id)
        if link is not None:
            link["meta"] = dict(meta)

    def find_print(self, project_id: int, job_id: str) -> dict[str, Any] | None:
        return next((row for row in self.prints if (row["project_id"], row["job_id"]) == (project_id, job_id)), None)

    async def add_project_print(
        self,
        project_id: int,
        project_file_id: int | None,
        job_id: str,
        duration_s: float | None,
        filament_g: float | None,
        cost_total: float | None,
    ) -> dict[str, Any]:
        stats = {"duration_s": duration_s, "filament_g": filament_g, "cost_total": cost_total}
        existing = self.find_print(project_id, job_id)
        if existing is not None:
            existing.update(stats)
            return dict(existing)
        row: dict[str, Any] = {
            "id": self.next_id("print"),
            "project_id": project_id,
            "project_file_id": project_file_id,
            "job_id": job_id,
            **stats,
        }
        self.prints.append(row)
        return dict(row)

    async def is_print_linked_to_project(self, project_id: int, job_id: str) -> bool:
        return self.find_print(project_id, job_id) is not None

    async def update_project_print_stats(
        self, project_id: int, job_id: str, duration_s: float | None, filament_g: float | None, cost_total: float | None
    ) -> None:
        row = self.find_print(project_id, job_id)
        if row is not None:
            row.update(duration_s=duration_s, filament_g=filament_g, cost_total=cost_total)

    async def delete_project_print(self, project_id: int, job_id: str) -> bool:
        row = self.find_print(project_id, job_id)
        if row is None:
            return False
        self.prints.remove(row)
        return True

    async def refresh_project_prints_stats(
        self, job_id: str, duration_s: float | None, filament_g: float | None, cost_total: float | None
    ) -> None:
        for row in self.prints:
            if row["job_id"] == job_id:
                row.update(duration_s=duration_s, filament_g=filament_g, cost_total=cost_total)

    async def get_project_for_job(self, job_id: str) -> dict[str, Any] | None:
        row = next((row for row in self.prints if row["job_id"] == job_id), None)
        if row is None:
            return None
        return {"id": row["project_id"], "name": self.projects[row["project_id"]]["name"]}
