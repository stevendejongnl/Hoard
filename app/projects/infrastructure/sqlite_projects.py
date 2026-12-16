"""The projects, their files, links and linked prints in SQLite: the queries. The tables are made by `schema`."""

import json
import time
from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol

import aiosqlite

from app.projects.domain.projects import fresh_project
from app.sqlite_helpers import escape_like, fetch_inserted_row


class ConnectionSource(Protocol):
    def open_connection(self) -> AbstractAsyncContextManager[aiosqlite.Connection]: ...


async def fetch_project_totals(connection: aiosqlite.Connection, project_id: int) -> dict[str, Any] | None:
    async with connection.execute(
        """SELECT p.*,
                  COALESCE(COUNT(pp.id), 0)  AS print_count,
                  SUM(pp.duration_s)          AS total_duration_s,
                  AVG(pp.duration_s)          AS avg_duration_s,
                  MAX(pp.duration_s)          AS max_duration_s,
                  SUM(pp.cost_total)           AS total_cost,
                  AVG(pp.cost_total)           AS avg_cost,
                  SUM(pp.filament_g)           AS total_filament_g
           FROM projects p
           LEFT JOIN project_prints pp ON pp.project_id = p.id
           WHERE p.id = ?
           GROUP BY p.id""",
        (project_id,),
    ) as cursor:
        row = await cursor.fetchone()
    return dict(row) if row else None


async def fetch_project_files(connection: aiosqlite.Connection, project_id: int) -> list[dict[str, Any]]:
    """The files of a project, each with the totals of the prints made from it, in one query."""
    async with connection.execute(
        """SELECT f.*,
                  COALESCE(COUNT(pp.id), 0) AS print_count,
                  SUM(pp.duration_s)         AS total_duration_s,
                  SUM(pp.cost_total)          AS total_cost,
                  SUM(pp.filament_g)          AS total_filament_g
           FROM project_files f
           LEFT JOIN project_prints pp ON pp.project_file_id = f.id
           WHERE f.project_id = ?
           GROUP BY f.id
           ORDER BY f.id""",
        (project_id,),
    ) as cursor:
        return [dict(row) for row in await cursor.fetchall()]


def parse_link_meta(link: dict[str, Any]) -> dict[str, Any]:
    if not link.get("meta"):
        return link
    try:
        return {**link, "meta": json.loads(link["meta"])}
    except Exception:
        return {**link, "meta": None}


async def fetch_project_links(connection: aiosqlite.Connection, project_id: int) -> list[dict[str, Any]]:
    async with connection.execute(
        "SELECT * FROM project_links WHERE project_id = ? ORDER BY id",
        (project_id,),
    ) as cursor:
        return [parse_link_meta(dict(row)) for row in await cursor.fetchall()]


async def fetch_project_prints(connection: aiosqlite.Connection, project_id: int) -> list[dict[str, Any]]:
    async with connection.execute(
        "SELECT * FROM project_prints WHERE project_id = ? ORDER BY id",
        (project_id,),
    ) as cursor:
        return [dict(row) for row in await cursor.fetchall()]


class SqliteProjectRepository:
    """The projects in the SQLite file of the database that gives the connections."""

    def __init__(self, connections: ConnectionSource) -> None:
        self.connections = connections

    def open_connection(self) -> AbstractAsyncContextManager[aiosqlite.Connection]:
        return self.connections.open_connection()

    async def list_projects(self) -> list[dict[str, Any]]:
        return await self.read_projects("", (), "")

    async def search_projects(self, query: str, limit: int) -> list[dict[str, Any]]:
        """Projects whose name or notes contain the query, ignoring case; `%` and `_` in the query are plain text."""
        pattern = f"%{escape_like(query.lower())}%"
        where = "WHERE lower(p.name) LIKE ? ESCAPE '\\' OR lower(COALESCE(p.notes, '')) LIKE ? ESCAPE '\\'"
        return await self.read_projects(where, (pattern, pattern), "LIMIT ?", limit)

    async def read_projects(
        self, where: str, parameters: tuple[Any, ...], limit_clause: str, *limit: int
    ) -> list[dict[str, Any]]:
        async with self.open_connection() as connection:
            async with connection.execute(
                f"""SELECT p.*,
                          COALESCE(COUNT(pp.id), 0)  AS print_count,
                          SUM(pp.duration_s)          AS total_duration_s,
                          AVG(pp.duration_s)          AS avg_duration_s,
                          MAX(pp.duration_s)          AS max_duration_s,
                          SUM(pp.cost_total)           AS total_cost,
                          AVG(pp.cost_total)           AS avg_cost,
                          SUM(pp.filament_g)           AS total_filament_g,
                          MAX(pp.job_id)              AS last_job_id
                   FROM projects p
                   LEFT JOIN project_prints pp ON pp.project_id = p.id
                   {where}
                   GROUP BY p.id
                   ORDER BY last_job_id DESC NULLS LAST, p.created_at DESC
                   {limit_clause}""",
                (*parameters, *limit),
            ) as cursor:
                return [dict(row) for row in await cursor.fetchall()]

    async def get_project(self, project_id: int) -> dict[str, Any] | None:
        async with self.open_connection() as connection:
            project = await fetch_project_totals(connection, project_id)
            if project is None:
                return None
            project["files"] = await fetch_project_files(connection, project_id)
            project["links"] = await fetch_project_links(connection, project_id)
            project["prints"] = await fetch_project_prints(connection, project_id)
            return project

    async def create_project(self, name: str) -> dict[str, Any]:
        async with self.open_connection() as connection:
            cursor = await connection.execute(
                "INSERT INTO projects (name, notes, created_at) VALUES (?, NULL, ?)",
                (name, int(time.time())),
            )
            await connection.commit()
            async with connection.execute("SELECT * FROM projects WHERE id = ?", (cursor.lastrowid,)) as lookup_cursor:
                fetched = await lookup_cursor.fetchone()
                assert fetched is not None
                return fresh_project(dict(fetched))

    async def update_project(self, project_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        if not data:
            return await self.get_project(project_id)
        async with self.open_connection() as connection:
            assignments = ", ".join(f"{column} = :{column}" for column in data)
            await connection.execute(
                f"UPDATE projects SET {assignments} WHERE id = :_id",
                {**data, "_id": project_id},
            )
            await connection.commit()
        return await self.get_project(project_id)

    async def delete_project(self, project_id: int) -> None:
        async with self.open_connection() as connection:
            await connection.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            await connection.commit()

    async def set_project_cover(self, project_id: int, cover_url: str | None, cover_link_id: int | None) -> None:
        async with self.open_connection() as connection:
            await connection.execute(
                "UPDATE projects SET cover_url = ?, cover_link_id = ? WHERE id = ?",
                (cover_url, cover_link_id, project_id),
            )
            await connection.commit()

    async def add_project_file(
        self, project_id: int, file_type: str, filename: str, label: str | None
    ) -> dict[str, Any]:
        async with self.open_connection() as connection:
            cursor = await connection.execute(
                "INSERT INTO project_files (project_id, type, filename, label) VALUES (?, ?, ?, ?)",
                (project_id, file_type, filename, label),
            )
            await connection.commit()
            return await fetch_inserted_row(connection, "project_files", cursor.lastrowid)

    async def get_project_file(self, file_id: int) -> dict[str, Any] | None:
        async with self.open_connection() as connection:
            async with connection.execute("SELECT * FROM project_files WHERE id = ?", (file_id,)) as lookup_cursor:
                row = await lookup_cursor.fetchone()
                return dict(row) if row else None

    async def delete_project_file(self, file_id: int) -> None:
        async with self.open_connection() as connection:
            await connection.execute("DELETE FROM project_files WHERE id = ?", (file_id,))
            await connection.commit()

    async def add_project_link(self, project_id: int, url: str, label: str | None) -> dict[str, Any]:
        async with self.open_connection() as connection:
            cursor = await connection.execute(
                "INSERT INTO project_links (project_id, url, label) VALUES (?, ?, ?)",
                (project_id, url, label),
            )
            await connection.commit()
            return await fetch_inserted_row(connection, "project_links", cursor.lastrowid)

    async def delete_project_link(self, project_id: int, link_id: int) -> bool:
        """Delete a link of the project; whether there was one."""
        async with self.open_connection() as connection:
            cursor = await connection.execute(
                "DELETE FROM project_links WHERE id = ? AND project_id = ?", (link_id, project_id)
            )
            await connection.commit()
            return cursor.rowcount > 0

    async def list_unenriched_links(self) -> list[dict[str, Any]]:
        """Return all project links that have no enrichment metadata yet."""
        async with self.open_connection() as connection:
            async with connection.execute("SELECT * FROM project_links WHERE meta IS NULL ORDER BY id") as cursor:
                return [dict(row) for row in await cursor.fetchall()]

    async def set_link_meta(self, link_id: int, meta: dict[str, Any]) -> None:
        async with self.open_connection() as connection:
            await connection.execute("UPDATE project_links SET meta = ? WHERE id = ?", (json.dumps(meta), link_id))
            await connection.commit()

    async def add_project_print(
        self,
        project_id: int,
        project_file_id: int | None,
        job_id: str,
        duration_s: float | None,
        filament_g: float | None,
        cost_total: float | None,
    ) -> dict[str, Any]:
        async with self.open_connection() as connection:
            await connection.execute(
                """INSERT INTO project_prints
                   (project_id, project_file_id, job_id, duration_s, filament_g, cost_total)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(project_id, job_id) DO UPDATE SET
                       duration_s = excluded.duration_s,
                       filament_g = excluded.filament_g,
                       cost_total = excluded.cost_total""",
                (project_id, project_file_id, job_id, duration_s, filament_g, cost_total),
            )
            await connection.commit()
            async with connection.execute(
                "SELECT * FROM project_prints WHERE project_id = ? AND job_id = ?",
                (project_id, job_id),
            ) as lookup_cursor:
                row = await lookup_cursor.fetchone()
                assert row is not None
                return dict(row)

    async def is_print_linked_to_project(self, project_id: int, job_id: str) -> bool:
        async with self.open_connection() as connection:
            cursor = await connection.execute(
                "SELECT 1 FROM project_prints WHERE project_id = ? AND job_id = ?", (project_id, job_id)
            )
            return await cursor.fetchone() is not None

    async def update_project_print_stats(
        self, project_id: int, job_id: str, duration_s: float | None, filament_g: float | None, cost_total: float | None
    ) -> None:
        async with self.open_connection() as connection:
            await connection.execute(
                """UPDATE project_prints
                   SET duration_s = ?, filament_g = ?, cost_total = ?
                   WHERE project_id = ? AND job_id = ?""",
                (duration_s, filament_g, cost_total, project_id, job_id),
            )
            await connection.commit()

    async def delete_project_print(self, project_id: int, job_id: str) -> bool:
        """Delete a print of the project; whether there was one."""
        async with self.open_connection() as connection:
            cursor = await connection.execute(
                "DELETE FROM project_prints WHERE project_id = ? AND job_id = ?",
                (project_id, job_id),
            )
            await connection.commit()
            return cursor.rowcount > 0

    async def refresh_project_prints_stats(
        self, job_id: str, duration_s: float | None, filament_g: float | None, cost_total: float | None
    ) -> None:
        """Update the stats of every project print with this job, so project totals follow the recorder."""
        async with self.open_connection() as connection:
            await connection.execute(
                """UPDATE project_prints
                   SET duration_s = ?, filament_g = ?, cost_total = ?
                   WHERE job_id = ?""",
                (duration_s, filament_g, cost_total, job_id),
            )
            await connection.commit()

    async def get_project_for_job(self, job_id: str) -> dict[str, Any] | None:
        """Return the first project linked to a job_id, or None."""
        async with self.open_connection() as connection:
            async with connection.execute(
                """SELECT pp.project_id AS id, p.name
                   FROM project_prints pp
                   JOIN projects p ON p.id = pp.project_id
                   WHERE pp.job_id = ?
                   LIMIT 1""",
                (job_id,),
            ) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None
