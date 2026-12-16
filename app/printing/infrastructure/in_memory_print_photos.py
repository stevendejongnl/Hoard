"""The print photos in memory, for a test or an app that keeps nothing."""

import time
from collections.abc import Callable
from typing import Any

from app.printing.infrastructure.in_memory_print_jobs import InMemoryPrintJobRepository


def is_late_webcam_photo(row: dict[str, Any], end_time: int | None, grace_s: int) -> bool:
    if end_time is None or row["source"] != "webcam":
        return False
    return row["captured_at"] > end_time + grace_s


class InMemoryPrintPhotoRepository:
    def __init__(self, jobs: InMemoryPrintJobRepository, clock: Callable[[], float] = time.time) -> None:
        self.jobs = jobs
        self.clock = clock
        self.rows: list[dict[str, Any]] = []
        self.last_identifier = 0

    async def add_print_photo(self, job_id: str, filename: str, source: str) -> dict[str, Any]:
        self.last_identifier += 1
        row = {
            "id": self.last_identifier,
            "job_id": job_id,
            "filename": filename,
            "source": source,
            "captured_at": int(self.clock()),
        }
        self.rows.append(row)
        return dict(row)

    async def list_print_photos(self, job_id: str) -> list[dict[str, Any]]:
        found = [dict(row) for row in self.rows if row["job_id"] == job_id]
        return sorted(found, key=lambda row: row["captured_at"])

    async def delete_print_photo(self, photo_id: int) -> None:
        self.rows = [row for row in self.rows if row["id"] != photo_id]

    async def cleanup_stale_webcam_photos(self, grace_s: int = 3600) -> int:
        kept = [
            row for row in self.rows if not is_late_webcam_photo(row, self.jobs.find_end_time(row["job_id"]), grace_s)
        ]
        return self.keep_only(kept)

    async def delete_stale_webcam_photos(self, job_id: str, print_end_time: int, grace_s: int = 3600) -> int:
        kept = [
            row
            for row in self.rows
            if row["job_id"] != job_id or not is_late_webcam_photo(row, print_end_time, grace_s)
        ]
        return self.keep_only(kept)

    def keep_only(self, kept: list[dict[str, Any]]) -> int:
        deleted = len(self.rows) - len(kept)
        self.rows = kept
        return deleted
