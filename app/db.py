import asyncio
import contextlib
import json
import time
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

import aiosqlite

from app.control.composition import create_control_schema
from app.health.composition import create_health_schema
from app.power.composition import create_power_schema
from app.printing.composition import create_print_schema
from app.projects.composition import create_project_schema
from app.spools.composition import create_spool_schema


async def _create_push_subscriptions(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS push_subscriptions (
            endpoint   TEXT PRIMARY KEY,
            p256dh     TEXT NOT NULL,
            auth       TEXT NOT NULL,
            created_at INTEGER NOT NULL
        )
    """)


async def create_detection_tables(connection: aiosqlite.Connection) -> None:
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
        schema_steps: Sequence[SchemaStep] = (
            create_spool_schema,
            create_power_schema,
            create_project_schema,
            create_control_schema,
            create_health_schema,
            create_print_schema,
        ),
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
            await _create_push_subscriptions(connection)
            await connection.commit()
            await create_detection_tables(connection)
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
