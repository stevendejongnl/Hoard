import asyncio
import contextlib
import json
import sqlite3
import time
from collections.abc import Callable
from typing import Any

import aiosqlite

from app.spools.contracts import DuplicateSpoolTagError


async def _table_has_column(connection: aiosqlite.Connection, table: str, column: str) -> bool:
    async with connection.execute(f"PRAGMA table_info({table})") as cursor:
        rows = await cursor.fetchall()
    return any(row[1] == column for row in rows)


async def _add_column_if_missing(connection: aiosqlite.Connection, table: str, column: str, definition: str) -> None:
    if await _table_has_column(connection, table, column):
        return
    await connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


async def _create_spools(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS spools (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            brand            TEXT    NOT NULL,
            material         TEXT    NOT NULL,
            color            TEXT    NOT NULL,
            color_hex        TEXT,
            cost_per_gram    REAL    NOT NULL,
            initial_weight_g REAL    NOT NULL,
            current_weight_g REAL    NOT NULL,
            notes            TEXT,
            active           INTEGER NOT NULL DEFAULT 0,
            created_at       INTEGER NOT NULL
        )
    """)
    async with connection.execute("PRAGMA table_info(spools)") as cursor:
        spool_columns = [row[1] for row in await cursor.fetchall()]
    if "tag_id" not in spool_columns:
        await connection.execute("ALTER TABLE spools ADD COLUMN tag_id TEXT")
    await connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_spools_tag_id ON spools(tag_id)")
    await _keep_one_spool_loaded(connection)


async def _keep_one_spool_loaded(connection: aiosqlite.Connection) -> None:
    """The printer holds one spool: of several in use, the newest stays, and the index keeps it that way."""
    await connection.execute("""
        UPDATE spools SET active = 0 WHERE active = 1 AND id != (
            SELECT id FROM spools WHERE active = 1 ORDER BY created_at DESC, id DESC LIMIT 1
        )
    """)
    await connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_spools_one_active ON spools(active) WHERE active = 1"
    )


async def _create_print_spools(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS print_spools (
            job_id          TEXT PRIMARY KEY,
            spool_id        INTEGER REFERENCES spools(id),
            filament_used_g REAL
        )
    """)
    # awaiting_charge: the print started, its filament is not taken off the spool yet. charged_g: what was taken off.
    await _add_column_if_missing(connection, "print_spools", "awaiting_charge", "INTEGER NOT NULL DEFAULT 0")
    await _add_column_if_missing(connection, "print_spools", "charged_g", "REAL")


async def _create_projects(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT    NOT NULL,
            notes      TEXT,
            created_at INTEGER NOT NULL
        )
    """)


async def _create_project_files(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS project_files (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            type       TEXT    NOT NULL,
            filename   TEXT    NOT NULL,
            label      TEXT
        )
    """)


async def _project_files_has_type_check(connection: aiosqlite.Connection) -> bool:
    async with connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='project_files'"
    ) as cursor:
        row = await cursor.fetchone()
    return bool(row and "CHECK" in (row[0] or ""))


async def _drop_project_files_type_check(connection: aiosqlite.Connection) -> None:
    """Migrate project_files to drop the CHECK constraint so any file extension is allowed."""
    if not await _project_files_has_type_check(connection):
        return
    await connection.commit()
    await connection.execute("BEGIN")
    await connection.execute("DROP TABLE IF EXISTS project_files_new")
    await connection.execute("""
        CREATE TABLE project_files_new (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            type       TEXT    NOT NULL,
            filename   TEXT    NOT NULL,
            label      TEXT
        )
    """)
    await connection.execute(
        "INSERT INTO project_files_new (id, project_id, type, filename, label) "
        "SELECT id, project_id, type, filename, label FROM project_files"
    )
    await connection.execute("DROP TABLE project_files")
    await connection.execute("ALTER TABLE project_files_new RENAME TO project_files")
    await connection.commit()


async def _create_project_links(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS project_links (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            url        TEXT    NOT NULL,
            label      TEXT
        )
    """)


async def _add_enrichment_columns(connection: aiosqlite.Connection) -> None:
    await _add_column_if_missing(connection, "project_links", "meta", "TEXT")
    await _add_column_if_missing(connection, "projects", "cover_url", "TEXT")
    await _add_column_if_missing(connection, "projects", "cover_link_id", "INTEGER")


async def _create_project_prints(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS project_prints (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id      INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            project_file_id INTEGER REFERENCES project_files(id) ON DELETE SET NULL,
            job_id          TEXT    NOT NULL,
            duration_s      REAL,
            filament_g      REAL,
            cost_total      REAL,
            UNIQUE(project_id, job_id)
        )
    """)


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
    await _add_column_if_missing(connection, "print_jobs", "gcode_meta", "TEXT")
    if await _table_has_column(connection, "print_jobs", "tags"):
        await connection.execute("ALTER TABLE print_jobs DROP COLUMN tags")  # tags is no longer used
    await _add_column_if_missing(connection, "print_jobs", "end_time", "INTEGER")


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
        CREATE TABLE IF NOT EXISTS auto_power_off_settings (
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
    await connection.execute("CREATE INDEX IF NOT EXISTS idx_project_prints_job_id ON project_prints(job_id)")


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


async def _fetch_project_totals(connection: aiosqlite.Connection, project_id: int) -> dict[str, Any] | None:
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


async def _fetch_project_files(connection: aiosqlite.Connection, project_id: int) -> list[dict[str, Any]]:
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


def _parse_link_meta(link: dict[str, Any]) -> dict[str, Any]:
    if not link.get("meta"):
        return link
    try:
        return {**link, "meta": json.loads(link["meta"])}
    except Exception:
        return {**link, "meta": None}


async def _fetch_project_links(connection: aiosqlite.Connection, project_id: int) -> list[dict[str, Any]]:
    async with connection.execute(
        "SELECT * FROM project_links WHERE project_id = ? ORDER BY id",
        (project_id,),
    ) as cursor:
        return [_parse_link_meta(dict(row)) for row in await cursor.fetchall()]


async def _fetch_project_prints(connection: aiosqlite.Connection, project_id: int) -> list[dict[str, Any]]:
    async with connection.execute(
        "SELECT * FROM project_prints WHERE project_id = ? ORDER BY id",
        (project_id,),
    ) as cursor:
        return [dict(row) for row in await cursor.fetchall()]


async def _move_charge(connection: aiosqlite.Connection, job_id: str, new_spool_id: int | None) -> None:
    """A print that moves to another spool takes the filament it was charged with along."""
    async with connection.execute("SELECT spool_id, charged_g FROM print_spools WHERE job_id = ?", (job_id,)) as cursor:
        row = await cursor.fetchone()
    if not row or not row[1] or row[0] == new_spool_id:
        return
    old_spool_id, grams = row[0], row[1]
    change = "UPDATE spools SET current_weight_g = ROUND(MAX(0, current_weight_g + ?), 2) WHERE id = ?"
    await connection.execute(change, (grams, old_spool_id))
    await connection.execute(change, (-grams, new_spool_id))


class UnitOfWork:
    """One unit of work on the shared connection of a Database: the writes of the block stay together, and a block that
    fails or does not commit is rolled back. The same task may enter again inside its own block."""

    def __init__(self, database: "Database") -> None:
        self.database = database

    async def __aenter__(self) -> aiosqlite.Connection:
        return await self.database.begin_unit_of_work()

    async def __aexit__(self, *exception_details: Any) -> None:
        await self.database.end_unit_of_work()


async def _remove_orphan_project_rows(connection: aiosqlite.Connection) -> None:
    """Rows that stayed behind while foreign keys were off: children of a project or file that is gone."""
    for table in ("project_files", "project_links", "project_prints"):
        await connection.execute(f"DELETE FROM {table} WHERE project_id NOT IN (SELECT id FROM projects)")
    await connection.execute(
        "UPDATE project_prints SET project_file_id = NULL "
        "WHERE project_file_id IS NOT NULL AND project_file_id NOT IN (SELECT id FROM project_files)"
    )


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


async def _fetch_inserted_row(connection: aiosqlite.Connection, table: str, row_id: int | None) -> dict[str, Any]:
    """The row an insert made, read back by its id. A row that is missing is an error, also under python -O."""
    async with connection.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)) as cursor:
        row = await cursor.fetchone()
    if row is None:
        raise LookupError(f"The row that was inserted into {table} is gone")
    return dict(row)


def escape_like(text: str) -> str:
    """The text with the wildcards of LIKE made plain, for use with ESCAPE '\\'."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class Database:
    """The SQLite database of Hoard. It keeps one long-lived connection, made through `connect` when it is first needed,
    so how the connection is made can be injected: a test or another caller creates its own Database for its own file.
    Each unit of work holds a lock, so writers wait for each other. Call `close` when the Database is no longer used."""

    def __init__(
        self,
        path: str = "",
        connect: Callable[..., aiosqlite.Connection] = aiosqlite.connect,
        timeout: float = 5,
    ) -> None:
        self.path = path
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
            await _create_spools(connection)
            await _create_print_spools(connection)
            await _create_projects(connection)
            await _create_project_files(connection)
            await _drop_project_files_type_check(connection)
            await _create_project_links(connection)
            await _add_enrichment_columns(connection)
            await connection.commit()
            await _create_project_prints(connection)
            await connection.commit()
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
            await _remove_orphan_project_rows(connection)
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

    async def get_auto_power_off_settings(self) -> dict[str, Any]:
        return await _load_settings(self, "auto_power_off_settings")

    async def save_auto_power_off_settings(self, values: dict[str, Any]) -> None:
        await _store_settings(self, "auto_power_off_settings", values)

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

    async def get_active_spool(self) -> dict[str, Any] | None:
        async with self.open_connection() as connection:
            async with connection.execute("SELECT * FROM spools WHERE active = 1 LIMIT 1") as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None

    async def list_spools(self) -> list[dict[str, Any]]:
        async with self.open_connection() as connection:
            async with connection.execute("SELECT * FROM spools ORDER BY active DESC, created_at DESC") as cursor:
                return [dict(row) for row in await cursor.fetchall()]

    async def search_spools(self, query: str, limit: int) -> list[dict[str, Any]]:
        """Spools whose brand, material or color contains the query, ignoring case."""
        pattern = f"%{escape_like(query.lower())}%"
        async with self.open_connection() as connection:
            async with connection.execute(
                """SELECT * FROM spools
                   WHERE lower(brand) LIKE ? ESCAPE '\\' OR lower(material) LIKE ? ESCAPE '\\'
                      OR lower(color) LIKE ? ESCAPE '\\'
                   ORDER BY active DESC, created_at DESC LIMIT ?""",
                (pattern, pattern, pattern, limit),
            ) as cursor:
                return [dict(row) for row in await cursor.fetchall()]

    async def get_spool(self, spool_id: int) -> dict[str, Any] | None:
        async with self.open_connection() as connection:
            return await self.read_spool_row(connection, spool_id)

    async def create_spool(self, data: dict[str, Any]) -> dict[str, Any]:
        try:
            return await self._insert_spool(data)
        except sqlite3.IntegrityError as exc:
            raise DuplicateSpoolTagError from exc

    async def _insert_spool(self, data: dict[str, Any]) -> dict[str, Any]:
        async with self.open_connection() as connection:
            if data.get("active"):
                await connection.execute("UPDATE spools SET active = 0")
            cursor = await connection.execute(
                """INSERT INTO spools
                   (brand, material, color, color_hex, cost_per_gram,
                    initial_weight_g, current_weight_g, notes, active, tag_id, created_at)
                   VALUES (:brand, :material, :color, :color_hex, :cost_per_gram,
                           :initial_weight_g, :current_weight_g, :notes, :active, :tag_id, :created_at)""",
                {**data, "active": data.get("active", 0), "tag_id": data.get("tag_id"), "created_at": int(time.time())},
            )
            await connection.commit()
            return await _fetch_inserted_row(connection, "spools", cursor.lastrowid)

    async def find_spool_by_tag(self, tag_id: str) -> dict[str, Any] | None:
        async with self.open_connection() as connection:
            async with connection.execute("SELECT * FROM spools WHERE tag_id = ?", (tag_id,)) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None

    async def update_spool(self, spool_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        try:
            return await self._write_spool(spool_id, data)
        except sqlite3.IntegrityError as exc:
            raise DuplicateSpoolTagError from exc

    async def _write_spool(self, spool_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        async with self.open_connection() as connection:
            if not data:
                return await self.read_spool_row(connection, spool_id)
            if data.get("active"):
                await connection.execute(
                    "UPDATE spools SET active = 0 WHERE id != ? AND EXISTS (SELECT 1 FROM spools WHERE id = ?)",
                    (spool_id, spool_id),
                )
            assignments = ", ".join(f"{column} = :{column}" for column in data)
            await connection.execute(
                f"UPDATE spools SET {assignments} WHERE id = :_id",
                {**data, "_id": spool_id},
            )
            await connection.commit()
            async with connection.execute("SELECT * FROM spools WHERE id = ?", (spool_id,)) as lookup_cursor:
                row = await lookup_cursor.fetchone()
                return dict(row) if row else None

    async def read_spool_row(self, connection: aiosqlite.Connection, spool_id: int) -> dict[str, Any] | None:
        async with connection.execute("SELECT * FROM spools WHERE id = ?", (spool_id,)) as lookup_cursor:
            row = await lookup_cursor.fetchone()
            return dict(row) if row else None

    async def delete_spool(self, spool_id: int) -> bool:
        async with self.open_connection() as connection:
            async with connection.execute(
                "SELECT 1 FROM print_spools WHERE spool_id = ? LIMIT 1", (spool_id,)
            ) as cursor:
                if await cursor.fetchone():
                    return False
            await connection.execute("DELETE FROM spools WHERE id = ?", (spool_id,))
            await connection.commit()
            return True

    async def note_print_start(self, job_id: str, spool_id: int | None) -> None:
        """Keep the spool a print started with; a print that has a spool already keeps it."""
        async with self.open_connection() as connection:
            await connection.execute(
                """INSERT INTO print_spools (job_id, spool_id, filament_used_g, awaiting_charge)
                   VALUES (?, ?, 0, 1) ON CONFLICT(job_id) DO NOTHING""",
                (job_id, spool_id),
            )
            await connection.commit()

    async def charge_print(self, job_id: str, grams: float) -> bool:
        """Take the filament of a print off its spool. Only the first call for a started print does that."""
        async with self.open_connection() as connection:
            cursor = await connection.execute(
                """UPDATE print_spools SET awaiting_charge = 0,
                   charged_g = COALESCE(MIN(?, (SELECT current_weight_g FROM spools WHERE id = print_spools.spool_id)), ?)
                   WHERE job_id = ? AND awaiting_charge = 1""",
                (grams, grams, job_id),
            )
            if cursor.rowcount == 0:
                return False
            await connection.execute(
                """UPDATE spools SET current_weight_g = ROUND(MAX(0, current_weight_g - ?), 2)
                   WHERE id = (SELECT spool_id FROM print_spools WHERE job_id = ?)""",
                (grams, job_id),
            )
            await connection.commit()
            return True

    async def list_jobs_awaiting_charge(self) -> set[str]:
        async with (
            self.open_connection() as connection,
            connection.execute("SELECT job_id FROM print_spools WHERE awaiting_charge = 1") as cursor,
        ):
            return {row[0] for row in await cursor.fetchall()}

    async def link_print_spool(self, job_id: str, spool_id: int | None, filament_used_g: float) -> None:
        async with self.open_connection() as connection:
            await _move_charge(connection, job_id, spool_id)
            await connection.execute(
                """INSERT INTO print_spools (job_id, spool_id, filament_used_g)
                   VALUES (?, ?, ?)
                   ON CONFLICT(job_id) DO UPDATE SET spool_id=excluded.spool_id,
                   filament_used_g=excluded.filament_used_g""",
                (job_id, spool_id, filament_used_g),
            )
            await connection.commit()

    async def list_print_spools(self) -> list[dict[str, Any]]:
        async with self.open_connection() as connection:
            async with connection.execute("SELECT job_id, spool_id, filament_used_g FROM print_spools") as cursor:
                return [dict(row) for row in await cursor.fetchall()]

    async def get_print_spool(self, job_id: str) -> dict[str, Any] | None:
        async with self.open_connection() as connection:
            async with connection.execute(
                """SELECT ps.*, s.brand, s.material, s.color, s.color_hex, s.cost_per_gram
                   FROM print_spools ps
                   LEFT JOIN spools s ON s.id = ps.spool_id
                   WHERE ps.job_id = ?""",
                (job_id,),
            ) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None

    async def list_projects(self) -> list[dict[str, Any]]:
        return await self._read_projects("", (), "")

    async def search_projects(self, query: str, limit: int) -> list[dict[str, Any]]:
        """Projects whose name or notes contain the query, ignoring case; `%` and `_` in the query are plain text."""
        pattern = f"%{escape_like(query.lower())}%"
        where = "WHERE lower(p.name) LIKE ? ESCAPE '\\' OR lower(COALESCE(p.notes, '')) LIKE ? ESCAPE '\\'"
        return await self._read_projects(where, (pattern, pattern), "LIMIT ?", limit)

    async def _read_projects(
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
            project = await _fetch_project_totals(connection, project_id)
            if project is None:
                return None
            project["files"] = await _fetch_project_files(connection, project_id)
            project["links"] = await _fetch_project_links(connection, project_id)
            project["prints"] = await _fetch_project_prints(connection, project_id)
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
                row = dict(fetched)
        row.update(
            {
                "print_count": 0,
                "total_duration_s": None,
                "total_cost": None,
                "total_filament_g": None,
                "files": [],
                "links": [],
                "prints": [],
                "cover_url": None,
                "cover_link_id": None,
            }
        )
        return row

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

    async def add_project_file(
        self, project_id: int, file_type: str, filename: str, label: str | None
    ) -> dict[str, Any]:
        async with self.open_connection() as connection:
            cursor = await connection.execute(
                "INSERT INTO project_files (project_id, type, filename, label) VALUES (?, ?, ?, ?)",
                (project_id, file_type, filename, label),
            )
            await connection.commit()
            return await _fetch_inserted_row(connection, "project_files", cursor.lastrowid)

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
            return await _fetch_inserted_row(connection, "project_links", cursor.lastrowid)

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

    async def set_link_meta(self, link_id: int, meta_json: str) -> None:
        async with self.open_connection() as connection:
            await connection.execute("UPDATE project_links SET meta = ? WHERE id = ?", (meta_json, link_id))
            await connection.commit()

    async def set_project_cover(self, project_id: int, cover_url: str | None, cover_link_id: int | None) -> None:
        async with self.open_connection() as connection:
            await connection.execute(
                "UPDATE projects SET cover_url = ?, cover_link_id = ? WHERE id = ?",
                (cover_url, cover_link_id, project_id),
            )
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
        """Update cached duration/filament/cost for all project_prints rows with this job_id.

        Called by the recorder after every InfluxDB write so project stats stay in sync automatically.
        """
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
            return await _fetch_inserted_row(connection, "print_photos", cursor.lastrowid)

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
