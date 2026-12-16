"""The layouts of the Control page in SQLite: one row for each device, the layout as JSON. The table is made by `schema`."""

import json
from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol

import aiosqlite


class ConnectionSource(Protocol):
    def open_connection(self) -> AbstractAsyncContextManager[aiosqlite.Connection]: ...


class SqliteControlLayoutRepository:
    def __init__(self, connections: ConnectionSource) -> None:
        self.connections = connections

    async def get_layout(self, device: str) -> dict[str, Any] | None:
        async with (
            self.connections.open_connection() as connection,
            connection.execute("SELECT layout FROM control_layouts WHERE device = ?", (device,)) as cursor,
        ):
            row = await cursor.fetchone()
        return json.loads(row[0]) if row else None

    async def save_layout(self, device: str, layout: dict[str, Any]) -> None:
        async with self.connections.open_connection() as connection:
            await connection.execute(
                "INSERT INTO control_layouts (device, layout) VALUES (?, ?) "
                "ON CONFLICT(device) DO UPDATE SET layout = excluded.layout",
                (device, json.dumps(layout)),
            )
            await connection.commit()

    async def delete_layout(self, device: str) -> None:
        async with self.connections.open_connection() as connection:
            await connection.execute("DELETE FROM control_layouts WHERE device = ?", (device,))
            await connection.commit()
