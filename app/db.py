import asyncio
import contextlib
import json
import time
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

import aiosqlite

from app.power.composition import create_power_schema
from app.projects.composition import create_project_schema
from app.spools.composition import create_spool_schema
from app.sqlite_helpers import add_column_if_missing, fetch_inserted_row, table_has_column


async def _create_print_jobs(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS print_jobs (
            job_id      TEXT PRIMARY KEY,
            notes       TEXT,
            settings    TEXT,
            created_at  INTEGER NOT NULL
        )
    """)


async def _create_print_photos(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS print_photos (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id      TEXT    NOT NULL,
            filename    TEXT    NOT NULL,
            source      TEXT    NOT NULL,
            captured_at INTEGER NOT NULL
        )
    """)


async def _migrate_print_jobs_columns(connection: aiosqlite.Connection) -> None:
    """gcode_meta stores slicer metadata as JSON, end_time the unix time a print completed."""
    await add_column_if_missing(connection, "print_jobs", "gcode_meta", "TEXT")
    if await table_has_column(connection, "print_jobs", "tags"):
        await connection.execute("ALTER TABLE print_jobs DROP COLUMN tags")  # tags is no longer used
    await add_column_if_missing(connection, "print_jobs", "end_time", "INTEGER")


async def _create_push_subscriptions(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS push_subscriptions (
            endpoint   TEXT PRIMARY KEY,
            p256dh     TEXT NOT NULL,
            auth       TEXT NOT NULL,
            created_at INTEGER NOT NULL
        )
    """)


async def _create_system_tables(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS system_faults (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            key        TEXT NOT NULL,
            severity   TEXT NOT NULL,
            source     TEXT NOT NULL,
            title      TEXT NOT NULL,
            detail     TEXT NOT NULL,
            first_seen INTEGER NOT NULL,
            last_seen  INTEGER NOT NULL,
            cleared_at INTEGER
        )
    """)
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS detection_settings (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS detection_alerts (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at INTEGER NOT NULL,
            filename   TEXT NOT NULL,
            score      REAL NOT NULL,
            detections TEXT NOT NULL,
            has_frame  INTEGER NOT NULL DEFAULT 0,
            verdict    TEXT
        )
    """)
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS hidden_system_rows (
            key TEXT PRIMARY KEY
        )
    """)
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS control_layouts (
            device TEXT PRIMARY KEY,
            layout TEXT NOT NULL
        )
    """)


async def _create_indexes(connection: aiosqlite.Connection) -> None:
    await connection.execute("CREATE INDEX IF NOT EXISTS idx_print_photos_job_id ON print_photos(job_id)")


IDENTIFIERS_PER_STATEMENT = 500


def _split_into_statements(identifiers: list[int]) -> list[list[int]]:
    """The identifiers in groups that fit in one statement, so a long list never meets the limit on parameters."""
    return [
        identifiers[start : start + IDENTIFIERS_PER_STATEMENT]
        for start in range(0, len(identifiers), IDENTIFIERS_PER_STATEMENT)
    ]


def _read_detection_alert(row: aiosqlite.Row) -> dict[str, Any]:
    alert = dict(row)
    alert["detections"] = json.loads(alert["detections"])
    alert["has_frame"] = bool(alert["has_frame"])
    return alert


def _detection_verdict_condition(verdict: str | None) -> tuple[str, tuple[str, ...]]:
    if verdict is None:
        return "", ()
    if verdict == "unlabelled":
        return "WHERE verdict IS NULL", ()
    return "WHERE verdict = ?", (verdict,)


SchemaStep = Callable[[aiosqlite.Connection], Awaitable[None]]


class UnitOfWork:
    """One unit of work on the shared connection of a Database: the writes of the block stay together, and a block that
    fails or does not commit is rolled back. The same task may enter again inside its own block."""

    def __init__(self, database: "Database") -> None:
        self.database = database

    async def __aenter__(self) -> aiosqlite.Connection:
        return await self.database.begin_unit_of_work()

    async def __aexit__(self, *exception_details: Any) -> None:
        await self.database.end_unit_of_work()


async def _load_settings(database: "Database", table: str) -> dict[str, Any]:
    """The key and value pairs of a settings table. The table name comes from the code, never from a request."""
    async with (
        database.open_connection() as connection,
        connection.execute(f"SELECT key, value FROM {table}") as cursor,
    ):
        return {key: json.loads(value) for key, value in await cursor.fetchall()}


async def _store_settings(database: "Database", table: str, values: dict[str, Any]) -> None:
    async with database.open_connection() as connection:
        await connection.executemany(
            f"INSERT INTO {table} (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            [(key, json.dumps(value)) for key, value in values.items()],
        )
        await connection.commit()


class Database:
    """The SQLite database of Hoard. It keeps one long-lived connection, made through `connect` when it is first needed,
    so how the connection is made can be injected: a test or another caller creates its own Database for its own file.
    Each unit of work holds a lock, so writers wait for each other. Call `close` when the Database is no longer used."""

    def __init__(
        self,
        path: str = "",
        connect: Callable[..., aiosqlite.Connection] = aiosqlite.connect,
        timeout: float = 5,
        schema_steps: Sequence[SchemaStep] = (create_spool_schema, create_power_schema, create_project_schema),
    ) -> None:
        self.path = path
        self.schema_steps = schema_steps
        self._connect = connect
        self._timeout = timeout
        self._lock = asyncio.Lock()
        self._owner: asyncio.Task[Any] | None = None
        self._depth = 0
        self._stack: contextlib.AsyncExitStack | None = None
        self._connection: aiosqlite.Connection | None = None

    async def initialise(self) -> None:
        async with self._connect(self.path) as connection:
            await connection.execute("PRAGMA journal_mode=WAL")
            await connection.execute("PRAGMA busy_timeout=5000")
            for schema_step in self.schema_steps:
                await schema_step(connection)
            await _create_print_jobs(connection)
            await _create_print_photos(connection)
            await connection.commit()
            await _migrate_print_jobs_columns(connection)
            await connection.commit()
            await _create_push_subscriptions(connection)
            await connection.commit()
            await _create_system_tables(connection)
            await connection.commit()
            await _create_indexes(connection)
            await connection.commit()

    def open_connection(self) -> UnitOfWork:
        return UnitOfWork(self)

    async def begin_unit_of_work(self) -> aiosqlite.Connection:
        if self._owner is asyncio.current_task():
            self._depth += 1
            return await self._shared_connection()
        await self._lock.acquire()
        try:
            connection = await self._shared_connection()
        except BaseException:
            self._lock.release()
            raise
        self._owner = asyncio.current_task()
        self._depth = 1
        return connection

    async def end_unit_of_work(self) -> None:
        self._depth -= 1
        if self._depth > 0:
            return
        try:
            await self._roll_back_open_transaction()
        finally:
            self._owner = None
            self._lock.release()

    async def _roll_back_open_transaction(self) -> None:
        if self._connection is not None and self._connection.in_transaction:
            await self._connection.rollback()

    async def _shared_connection(self) -> aiosqlite.Connection:
        if self._connection is not None:
            return self._connection
        stack = contextlib.AsyncExitStack()
        connection = await stack.enter_async_context(self._connect(self.path, timeout=self._timeout))
        connection.row_factory = aiosqlite.Row
        await connection.execute("PRAGMA foreign_keys = ON")
        await connection.execute(f"PRAGMA busy_timeout = {int(self._timeout * 1000)}")
        self._stack, self._connection = stack, connection
        return connection

    async def close(self) -> None:
        async with self._lock:
            stack, self._stack, self._connection = self._stack, None, None
            if stack is not None:
                await stack.aclose()

    async def record_system_faults(self, faults: list[dict[str, Any]], now: int) -> None:
        """Brings the open faults in line with what is wrong now: new ones start, gone ones are cleared."""
        async with self.open_connection() as connection:
            await self._clear_gone_system_faults(connection, [fault["key"] for fault in faults], now)
            for fault in faults:
                await self._save_system_fault(connection, fault, now)
            await connection.commit()

    async def _clear_gone_system_faults(self, connection: aiosqlite.Connection, keys: list[str], now: int) -> None:
        placeholders = ",".join("?" for _ in keys)
        await connection.execute(
            f"UPDATE system_faults SET cleared_at = ? WHERE cleared_at IS NULL AND key NOT IN ({placeholders})",
            (now, *keys),
        )

    async def _save_system_fault(self, connection: aiosqlite.Connection, fault: dict[str, Any], now: int) -> None:
        cursor = await connection.execute(
            "UPDATE system_faults SET last_seen = ?, detail = ? WHERE cleared_at IS NULL AND key = ?",
            (now, fault["detail"], fault["key"]),
        )
        if cursor.rowcount > 0:
            return
        await connection.execute(
            """INSERT INTO system_faults (key, severity, source, title, detail, first_seen, last_seen)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (fault["key"], fault["severity"], fault["source"], fault["title"], fault["detail"], now, now),
        )

    async def list_system_faults(self, limit: int = 100) -> list[dict[str, Any]]:
        async with self.open_connection() as connection:
            async with connection.execute(
                "SELECT * FROM system_faults ORDER BY first_seen DESC, id DESC LIMIT ?", (limit,)
            ) as cursor:
                return [dict(row) for row in await cursor.fetchall()]

    async def prune_system_faults(self, keep: int = 500) -> None:
        async with self.open_connection() as connection:
            await connection.execute(
                """DELETE FROM system_faults WHERE cleared_at IS NOT NULL AND id NOT IN
                   (SELECT id FROM system_faults ORDER BY first_seen DESC, id DESC LIMIT ?)""",
                (keep,),
            )
            await connection.commit()

    async def get_detection_settings(self) -> dict[str, Any]:
        return await _load_settings(self, "detection_settings")

    async def save_detection_settings(self, values: dict[str, Any]) -> None:
        await _store_settings(self, "detection_settings", values)

    async def add_detection_alert(
        self, created_at: int, filename: str, score: float, detections: list[dict[str, Any]]
    ) -> int:
        async with self.open_connection() as connection:
            cursor = await connection.execute(
                "INSERT INTO detection_alerts (created_at, filename, score, detections) VALUES (?, ?, ?, ?)",
                (created_at, filename, score, json.dumps(detections)),
            )
            await connection.commit()
            return cursor.lastrowid or 0

    async def mark_detection_alert_has_frame(self, alert_id: int) -> None:
        async with self.open_connection() as connection:
            await connection.execute("UPDATE detection_alerts SET has_frame = 1 WHERE id = ?", (alert_id,))
            await connection.commit()

    async def get_detection_alert(self, alert_id: int) -> dict[str, Any] | None:
        async with self.open_connection() as connection:
            async with connection.execute("SELECT * FROM detection_alerts WHERE id = ?", (alert_id,)) as cursor:
                row = await cursor.fetchone()
        return _read_detection_alert(row) if row else None

    async def list_detection_alerts(self, limit: int = 200, verdict: str | None = None) -> list[dict[str, Any]]:
        """Newest first. A verdict of "unlabelled" lists the alerts that have none yet."""
        condition, arguments = _detection_verdict_condition(verdict)
        async with self.open_connection() as connection:
            async with connection.execute(
                f"SELECT * FROM detection_alerts {condition} ORDER BY created_at DESC, id DESC LIMIT ?",
                (*arguments, limit),
            ) as cursor:
                return [_read_detection_alert(row) for row in await cursor.fetchall()]

    async def list_dataset_alerts(self) -> list[dict[str, Any]]:
        """The labelled alerts that kept a frame, newest first: what a training dataset is made of."""
        async with self.open_connection() as connection:
            async with connection.execute(
                "SELECT * FROM detection_alerts WHERE verdict IS NOT NULL AND has_frame = 1 "
                "ORDER BY created_at DESC, id DESC"
            ) as cursor:
                return [_read_detection_alert(row) for row in await cursor.fetchall()]

    async def list_labelled_detection_scores(self, limit: int = 500) -> list[dict[str, Any]]:
        """The verdict and the score of the newest labelled alerts, newest first, without reading the detections."""
        async with self.open_connection() as connection:
            async with connection.execute(
                "SELECT verdict, score FROM detection_alerts WHERE verdict IS NOT NULL "
                "ORDER BY created_at DESC, id DESC LIMIT ?",
                (limit,),
            ) as cursor:
                return [dict(row) for row in await cursor.fetchall()]

    async def set_detection_verdicts(self, alert_ids: list[int], verdict: str | None) -> None:
        async with self.open_connection() as connection:
            for ids in _split_into_statements(alert_ids):
                placeholders = ",".join("?" for _ in ids)
                await connection.execute(
                    f"UPDATE detection_alerts SET verdict = ? WHERE id IN ({placeholders})", (verdict, *ids)
                )
            await connection.commit()

    async def delete_detection_alerts_beyond(self, keep: int) -> list[int]:
        """Deletes all but the newest alerts and returns the ids that went."""
        async with self.open_connection() as connection:
            async with connection.execute(
                "SELECT id FROM detection_alerts ORDER BY created_at DESC, id DESC LIMIT -1 OFFSET ?", (keep,)
            ) as cursor:
                removed = [row[0] for row in await cursor.fetchall()]
            await connection.execute(
                "DELETE FROM detection_alerts WHERE id IN "
                "(SELECT id FROM detection_alerts ORDER BY created_at DESC, id DESC LIMIT -1 OFFSET ?)",
                (keep,),
            )
            await connection.commit()
        return removed

    async def get_control_layout(self, device: str) -> dict[str, Any] | None:
        async with (
            self.open_connection() as connection,
            connection.execute("SELECT layout FROM control_layouts WHERE device = ?", (device,)) as cursor,
        ):
            row = await cursor.fetchone()
        return json.loads(row[0]) if row else None

    async def save_control_layout(self, device: str, layout: dict[str, Any]) -> None:
        async with self.open_connection() as connection:
            await connection.execute(
                "INSERT INTO control_layouts (device, layout) VALUES (?, ?) "
                "ON CONFLICT(device) DO UPDATE SET layout = excluded.layout",
                (device, json.dumps(layout)),
            )
            await connection.commit()

    async def delete_control_layout(self, device: str) -> None:
        async with self.open_connection() as connection:
            await connection.execute("DELETE FROM control_layouts WHERE device = ?", (device,))
            await connection.commit()

    async def list_hidden_system_rows(self) -> list[str]:
        async with (
            self.open_connection() as connection,
            connection.execute("SELECT key FROM hidden_system_rows") as cursor,
        ):
            return [row[0] for row in await cursor.fetchall()]

    async def set_hidden_system_rows(self, keys: list[str]) -> None:
        async with self.open_connection() as connection:
            await connection.execute("DELETE FROM hidden_system_rows")
            await connection.executemany(
                "INSERT OR IGNORE INTO hidden_system_rows (key) VALUES (?)", [(key,) for key in keys]
            )
            await connection.commit()

    async def get_or_create_print_job(self, job_id: str) -> dict[str, Any]:
        """Return existing print_jobs row, creating it if necessary."""
        async with self.open_connection() as connection:
            await connection.execute(
                "INSERT OR IGNORE INTO print_jobs (job_id, created_at) VALUES (?, ?)",
                (job_id, int(time.time())),
            )
            await connection.commit()
            async with connection.execute("SELECT * FROM print_jobs WHERE job_id = ?", (job_id,)) as cursor:
                row = await cursor.fetchone()
                assert row is not None
                result = dict(row)
        # Deserialize JSON-stored fields
        for field, default in (("settings", None), ("gcode_meta", None)):
            raw = result.get(field)
            if raw is not None:
                try:
                    result[field] = json.loads(raw)
                except Exception:
                    result[field] = default
            else:
                result[field] = default
        return result

    async def update_print_job(self, job_id: str, data: dict[str, Any]) -> dict[str, Any]:
        """Update allowed fields on a print_jobs row and return the updated row."""
        allowed = {column: value for column, value in data.items() if column in ("notes", "settings", "gcode_meta")}
        if allowed:
            assignments = ", ".join(f"{column} = :{column}" for column in allowed)
            async with self.open_connection() as connection:
                await connection.execute(
                    f"UPDATE print_jobs SET {assignments} WHERE job_id = :_id",
                    {**allowed, "_id": job_id},
                )
                await connection.commit()
        return await self.get_or_create_print_job(job_id)

    async def add_print_photo(self, job_id: str, filename: str, source: str) -> dict[str, Any]:
        """Insert a photo record and return it."""
        async with self.open_connection() as connection:
            cursor = await connection.execute(
                "INSERT INTO print_photos (job_id, filename, source, captured_at) VALUES (?, ?, ?, ?)",
                (job_id, filename, source, int(time.time())),
            )
            await connection.commit()
            return await fetch_inserted_row(connection, "print_photos", cursor.lastrowid)

    async def list_print_photos(self, job_id: str) -> list[dict[str, Any]]:
        async with self.open_connection() as connection:
            async with connection.execute(
                "SELECT * FROM print_photos WHERE job_id = ? ORDER BY captured_at",
                (job_id,),
            ) as cursor:
                return [dict(row) for row in await cursor.fetchall()]

    async def delete_print_photo(self, photo_id: int) -> None:
        async with self.open_connection() as connection:
            await connection.execute("DELETE FROM print_photos WHERE id = ?", (photo_id,))
            await connection.commit()

    async def set_print_end_time(self, job_id: str, end_time: int) -> None:
        async with self.open_connection() as connection:
            await connection.execute(
                "UPDATE print_jobs SET end_time = ? WHERE job_id = ? AND end_time IS NULL",
                (end_time, job_id),
            )
            await connection.commit()

    async def bulk_set_print_end_times(self, job_end_times: dict[str, int]) -> None:
        """Set end_time for many jobs at once (only fills nulls). Used by reconcile."""
        if not job_end_times:
            return
        async with self.open_connection() as connection:
            await connection.executemany(
                "UPDATE print_jobs SET end_time = ? WHERE job_id = ? AND end_time IS NULL",
                [(end_time, job_id) for job_id, end_time in job_end_times.items()],
            )
            await connection.commit()

    async def cleanup_stale_webcam_photos(self, grace_s: int = 3600) -> int:
        """Delete webcam photos captured > grace_s after their print ended.

        Only acts on jobs that have a known end_time. Returns total deleted count.
        """
        async with self.open_connection() as connection:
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
        async with self.open_connection() as connection:
            cursor = await connection.execute(
                "DELETE FROM print_photos WHERE job_id = ? AND source = 'webcam' AND captured_at > ?",
                (job_id, cutoff),
            )
            await connection.commit()
            return cursor.rowcount or 0

    async def add_push_subscription(self, endpoint: str, p256dh: str, auth: str) -> None:
        async with self.open_connection() as connection:
            await connection.execute(
                """INSERT INTO push_subscriptions (endpoint, p256dh, auth, created_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(endpoint) DO UPDATE SET p256dh = excluded.p256dh, auth = excluded.auth""",
                (endpoint, p256dh, auth, int(time.time())),
            )
            await connection.commit()

    async def get_push_subscriptions(self) -> list[dict[str, Any]]:
        async with self.open_connection() as connection:
            async with connection.execute("SELECT * FROM push_subscriptions") as cursor:
                return [dict(row) for row in await cursor.fetchall()]

    async def remove_push_subscription(self, endpoint: str) -> None:
        async with self.open_connection() as connection:
            await connection.execute("DELETE FROM push_subscriptions WHERE endpoint = ?", (endpoint,))
            await connection.commit()

    async def get_print_detail_counts(self, job_ids: list[str]) -> dict[str, dict[str, Any]]:
        """Return has_detail and photo_count for each job_id in a single batch query."""
        if not job_ids:
            return {}
        placeholders = ",".join("?" * len(job_ids))
        result: dict[str, dict[str, Any]] = {job_id: {"has_detail": False, "photo_count": 0} for job_id in job_ids}
        async with self.open_connection() as connection:
            async with connection.execute(
                f"SELECT job_id FROM print_jobs WHERE job_id IN ({placeholders})",
                job_ids,
            ) as cursor:
                for row in await cursor.fetchall():
                    result[row["job_id"]]["has_detail"] = True
            async with connection.execute(
                f"SELECT job_id, COUNT(*) AS photo_count FROM print_photos WHERE job_id IN ({placeholders}) GROUP BY job_id",
                job_ids,
            ) as cursor:
                for row in await cursor.fetchall():
                    result[row["job_id"]]["photo_count"] = row["photo_count"]
        return result
