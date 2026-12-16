"""The read model of the history list: which prints have details, and how many photos each one has."""

from typing import Any

import aiosqlite

from app.printing.infrastructure.connection_source import ConnectionSource


class SqlitePrintDetailCounts:
    def __init__(self, connections: ConnectionSource) -> None:
        self.connections = connections

    async def get_print_detail_counts(self, job_ids: list[str]) -> dict[str, dict[str, Any]]:
        """Return has_detail and photo_count for each job_id in a single batch query."""
        if not job_ids:
            return {}
        result: dict[str, dict[str, Any]] = {job_id: {"has_detail": False, "photo_count": 0} for job_id in job_ids}
        async with self.connections.open_connection() as connection:
            await self.mark_jobs_with_detail(connection, job_ids, result)
            await self.count_photos(connection, job_ids, result)
        return result

    async def mark_jobs_with_detail(
        self, connection: aiosqlite.Connection, job_ids: list[str], result: dict[str, dict[str, Any]]
    ) -> None:
        placeholders = ",".join("?" * len(job_ids))
        async with connection.execute(
            f"SELECT job_id FROM print_jobs WHERE job_id IN ({placeholders})",
            job_ids,
        ) as cursor:
            for row in await cursor.fetchall():
                result[row["job_id"]]["has_detail"] = True

    async def count_photos(
        self, connection: aiosqlite.Connection, job_ids: list[str], result: dict[str, dict[str, Any]]
    ) -> None:
        placeholders = ",".join("?" * len(job_ids))
        async with connection.execute(
            f"SELECT job_id, COUNT(*) AS photo_count FROM print_photos WHERE job_id IN ({placeholders}) GROUP BY job_id",
            job_ids,
        ) as cursor:
            for row in await cursor.fetchall():
                result[row["job_id"]]["photo_count"] = row["photo_count"]
