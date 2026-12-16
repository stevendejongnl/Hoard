"""The print jobs in memory, for a test or an app that keeps nothing."""

import time
from collections.abc import Callable
from typing import Any

from app.printing.domain.print_job import read_print_job, select_updatable_fields


class InMemoryPrintJobRepository:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self.rows: dict[str, dict[str, Any]] = {}
        self.clock = clock

    async def get_or_create_print_job(self, job_id: str) -> dict[str, Any]:
        if job_id not in self.rows:
            self.rows[job_id] = self.new_row(job_id)
        return read_print_job(self.rows[job_id])

    def new_row(self, job_id: str) -> dict[str, Any]:
        return {
            "job_id": job_id,
            "notes": None,
            "settings": None,
            "created_at": int(self.clock()),
            "gcode_meta": None,
            "end_time": None,
        }

    async def update_print_job(self, job_id: str, data: dict[str, Any]) -> dict[str, Any]:
        if job_id in self.rows:
            self.rows[job_id].update(select_updatable_fields(data))
        return await self.get_or_create_print_job(job_id)

    async def set_print_end_time(self, job_id: str, end_time: int) -> None:
        row = self.rows.get(job_id)
        if row is None or row["end_time"] is not None:
            return
        row["end_time"] = end_time

    async def bulk_set_print_end_times(self, job_end_times: dict[str, int]) -> None:
        for job_id, end_time in job_end_times.items():
            await self.set_print_end_time(job_id, end_time)

    def find_end_time(self, job_id: str) -> int | None:
        return self.rows.get(job_id, {}).get("end_time")
