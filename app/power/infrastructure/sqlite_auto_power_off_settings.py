"""The auto power-off settings in SQLite: one row for each setting, the value as JSON. The table is made by `schema`."""

import json
from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol

import aiosqlite


class ConnectionSource(Protocol):
    def open_connection(self) -> AbstractAsyncContextManager[aiosqlite.Connection]: ...


class SqliteAutoPowerOffSettingsStore:
    def __init__(self, connections: ConnectionSource) -> None:
        self.connections = connections

    async def load_values(self) -> dict[str, Any]:
        async with (
            self.connections.open_connection() as connection,
            connection.execute("SELECT key, value FROM auto_power_off_settings") as cursor,
        ):
            return {key: json.loads(value) for key, value in await cursor.fetchall()}

    async def save_values(self, values: dict[str, Any]) -> None:
        async with self.connections.open_connection() as connection:
            await connection.executemany(
                "INSERT INTO auto_power_off_settings (key, value) VALUES (?, ?)"
                " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                [(key, json.dumps(value)) for key, value in values.items()],
            )
            await connection.commit()
