"""The faults in SQLite: one row for each time a fault was open. The table is made by `schema`."""

from collections.abc import Mapping, Sequence
from typing import Any

import aiosqlite

from app.health.infrastructure.connection_source import ConnectionSource


class SqliteSystemFaultRepository:
    def __init__(self, connections: ConnectionSource) -> None:
        self.connections = connections

    async def record_system_faults(self, faults: Sequence[Mapping[str, Any]], now: int) -> None:
        """Brings the open faults in line with what is wrong now: new ones start, gone ones are cleared."""
        async with self.connections.open_connection() as connection:
            await self.clear_gone_faults(connection, [fault["key"] for fault in faults], now)
            for fault in faults:
                await self.save_fault(connection, fault, now)
            await connection.commit()

    async def clear_gone_faults(self, connection: aiosqlite.Connection, keys: list[str], now: int) -> None:
        placeholders = ",".join("?" for _ in keys)
        await connection.execute(
            f"UPDATE system_faults SET cleared_at = ? WHERE cleared_at IS NULL AND key NOT IN ({placeholders})",
            (now, *keys),
        )

    async def save_fault(self, connection: aiosqlite.Connection, fault: Mapping[str, Any], now: int) -> None:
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
        async with (
            self.connections.open_connection() as connection,
            connection.execute(
                "SELECT * FROM system_faults ORDER BY first_seen DESC, id DESC LIMIT ?", (limit,)
            ) as cursor,
        ):
            return [dict(row) for row in await cursor.fetchall()]

    async def prune_system_faults(self, keep: int = 500) -> None:
        async with self.connections.open_connection() as connection:
            await connection.execute(
                """DELETE FROM system_faults WHERE cleared_at IS NOT NULL AND id NOT IN
                   (SELECT id FROM system_faults ORDER BY first_seen DESC, id DESC LIMIT ?)""",
                (keep,),
            )
            await connection.commit()
