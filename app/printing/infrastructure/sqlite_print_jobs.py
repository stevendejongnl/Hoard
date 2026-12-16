"""The print jobs in SQLite: one row for each print. The table is made by `schema`."""

import time
from collections.abc import Callable
from typing import Any

from app.printing.domain.print_job import read_print_job, select_updatable_fields
from app.printing.infrastructure.connection_source import ConnectionSource


class SqlitePrintJobRepository:
    def __init__(self, connections: ConnectionSource, clock: Callable[[], float] = time.time) -> None:
        self.connections = connections
        self.clock = clock

    async def get_or_create_print_job(self, job_id: str) -> dict[str, Any]:
        """Return existing print_jobs row, creating it if necessary."""
        async with self.connections.open_connection() as connection:
            await connection.execute(
                "INSERT OR IGNORE INTO print_jobs (job_id, created_at) VALUES (?, ?)",
                (job_id, int(self.clock())),
            )
            await connection.commit()
            async with connection.execute("SELECT * FROM print_jobs WHERE job_id = ?", (job_id,)) as cursor:
                row = await cursor.fetchone()
                assert row is not None
                return read_print_job(dict(row))

    async def update_print_job(self, job_id: str, data: dict[str, Any]) -> dict[str, Any]:
        """Update allowed fields on a print_jobs row and return the updated row."""
        allowed = select_updatable_fields(data)
        if allowed:
            await self.write_fields(job_id, allowed)
        return await self.get_or_create_print_job(job_id)

    async def write_fields(self, job_id: str, fields: dict[str, Any]) -> None:
        assignments = ", ".join(f"{column} = :{column}" for column in fields)
        async with self.connections.open_connection() as connection:
            await connection.execute(
                f"UPDATE print_jobs SET {assignments} WHERE job_id = :_id",
                {**fields, "_id": job_id},
            )
            await connection.commit()

    async def set_print_end_time(self, job_id: str, end_time: int) -> None:
        async with self.connections.open_connection() as connection:
            await connection.execute(
                "UPDATE print_jobs SET end_time = ? WHERE job_id = ? AND end_time IS NULL",
                (end_time, job_id),
            )
            await connection.commit()

    async def bulk_set_print_end_times(self, job_end_times: dict[str, int]) -> None:
        """Set end_time for many jobs at once (only fills nulls). Used by reconcile."""
        if not job_end_times:
            return
        async with self.connections.open_connection() as connection:
            await connection.executemany(
                "UPDATE print_jobs SET end_time = ? WHERE job_id = ? AND end_time IS NULL",
                [(end_time, job_id) for job_id, end_time in job_end_times.items()],
            )
            await connection.commit()
