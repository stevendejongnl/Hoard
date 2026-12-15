"""The spools and their print links in SQLite: the tables and the queries.

The rules of meaning stay in the domain. The SQL here keeps what must be one atomic step: the single loaded spool, the
charge of a print that happens once, and the refund when a print moves to another spool.
"""

import sqlite3
import time
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Any

import aiosqlite

from app.spools.domain.errors import DuplicateSpoolTagError
from app.sqlite_helpers import add_column_if_missing, escape_like, fetch_inserted_row


async def create_spools(connection: aiosqlite.Connection) -> None:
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
    await keep_one_spool_loaded(connection)


async def keep_one_spool_loaded(connection: aiosqlite.Connection) -> None:
    """The printer holds one spool: of several in use, the newest stays, and the index keeps it that way."""
    await connection.execute("""
        UPDATE spools SET active = 0 WHERE active = 1 AND id != (
            SELECT id FROM spools WHERE active = 1 ORDER BY created_at DESC, id DESC LIMIT 1
        )
    """)
    await connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_spools_one_active ON spools(active) WHERE active = 1"
    )


async def create_print_spools(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS print_spools (
            job_id          TEXT PRIMARY KEY,
            spool_id        INTEGER REFERENCES spools(id),
            filament_used_g REAL
        )
    """)
    # awaiting_charge: the print started, its filament is not taken off the spool yet. charged_g: what was taken off.
    await add_column_if_missing(connection, "print_spools", "awaiting_charge", "INTEGER NOT NULL DEFAULT 0")
    await add_column_if_missing(connection, "print_spools", "charged_g", "REAL")


async def create_spool_tables(connection: aiosqlite.Connection) -> None:
    await create_spools(connection)
    await create_print_spools(connection)


async def move_charge(connection: aiosqlite.Connection, job_id: str, new_spool_id: int | None) -> None:
    """A print that moves to another spool takes the filament it was charged with along."""
    async with connection.execute("SELECT spool_id, charged_g FROM print_spools WHERE job_id = ?", (job_id,)) as cursor:
        row = await cursor.fetchone()
    if not row or not row[1] or row[0] == new_spool_id:
        return
    old_spool_id, grams = row[0], row[1]
    change = "UPDATE spools SET current_weight_g = ROUND(MAX(0, current_weight_g + ?), 2) WHERE id = ?"
    await connection.execute(change, (grams, old_spool_id))
    await connection.execute(change, (-grams, new_spool_id))


class SqliteSpoolQueries:
    """The spool queries of the database. The class that mixes it in gives `open_connection`."""

    open_connection: Callable[[], AbstractAsyncContextManager[aiosqlite.Connection]]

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
            return await self.insert_spool(data)
        except sqlite3.IntegrityError as exc:
            raise DuplicateSpoolTagError from exc

    async def insert_spool(self, data: dict[str, Any]) -> dict[str, Any]:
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
            return await fetch_inserted_row(connection, "spools", cursor.lastrowid)

    async def find_spool_by_tag(self, tag_id: str) -> dict[str, Any] | None:
        async with self.open_connection() as connection:
            async with connection.execute("SELECT * FROM spools WHERE tag_id = ?", (tag_id,)) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None

    async def update_spool(self, spool_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        try:
            return await self.write_spool(spool_id, data)
        except sqlite3.IntegrityError as exc:
            raise DuplicateSpoolTagError from exc

    async def write_spool(self, spool_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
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
            await move_charge(connection, job_id, spool_id)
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
