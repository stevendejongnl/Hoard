"""The print photos in SQLite: one row for each photo. The table is made by `schema`."""

import time
from collections.abc import Callable
from typing import Any

from app.printing.infrastructure.connection_source import ConnectionSource
from app.sqlite_helpers import fetch_inserted_row


class SqlitePrintPhotoRepository:
    def __init__(self, connections: ConnectionSource, clock: Callable[[], float] = time.time) -> None:
        self.connections = connections
        self.clock = clock

    async def add_print_photo(self, job_id: str, filename: str, source: str) -> dict[str, Any]:
        """Insert a photo record and return it."""
        async with self.connections.open_connection() as connection:
            cursor = await connection.execute(
                "INSERT INTO print_photos (job_id, filename, source, captured_at) VALUES (?, ?, ?, ?)",
                (job_id, filename, source, int(self.clock())),
            )
            await connection.commit()
            return await fetch_inserted_row(connection, "print_photos", cursor.lastrowid)

    async def list_print_photos(self, job_id: str) -> list[dict[str, Any]]:
        async with (
            self.connections.open_connection() as connection,
            connection.execute(
                "SELECT * FROM print_photos WHERE job_id = ? ORDER BY captured_at",
                (job_id,),
            ) as cursor,
        ):
            return [dict(row) for row in await cursor.fetchall()]

    async def delete_print_photo(self, photo_id: int) -> None:
        async with self.connections.open_connection() as connection:
            await connection.execute("DELETE FROM print_photos WHERE id = ?", (photo_id,))
            await connection.commit()

    async def cleanup_stale_webcam_photos(self, grace_s: int = 3600) -> int:
        """Delete webcam photos captured > grace_s after their print ended.

        Only acts on jobs that have a known end_time. Returns total deleted count.
        """
        async with self.connections.open_connection() as connection:
            cursor = await connection.execute(
                """
                DELETE FROM print_photos
                WHERE source = 'webcam'
                  AND id IN (
                    SELECT pp.id FROM print_photos pp
                    JOIN print_jobs pj ON pj.job_id = pp.job_id
                    WHERE pj.end_time IS NOT NULL
                      AND pp.captured_at > pj.end_time + ?
                  )
                """,
                (grace_s,),
            )
            await connection.commit()
            return cursor.rowcount or 0

    async def delete_stale_webcam_photos(self, job_id: str, print_end_time: int, grace_s: int = 3600) -> int:
        """Delete webcam photos captured more than grace_s after the print ended.

        Returns count of deleted rows. Used to clean up snapshots taken during reconcile backfill.
        """
        cutoff = print_end_time + grace_s
        async with self.connections.open_connection() as connection:
            cursor = await connection.execute(
                "DELETE FROM print_photos WHERE job_id = ? AND source = 'webcam' AND captured_at > ?",
                (job_id, cutoff),
            )
            await connection.commit()
            return cursor.rowcount or 0
