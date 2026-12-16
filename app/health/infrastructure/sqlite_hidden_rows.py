"""The hidden rows of the system page in SQLite: one row for each key. The table is made by `schema`."""

from app.health.infrastructure.connection_source import ConnectionSource


class SqliteHiddenRowsRepository:
    def __init__(self, connections: ConnectionSource) -> None:
        self.connections = connections

    async def list_hidden_system_rows(self) -> list[str]:
        async with (
            self.connections.open_connection() as connection,
            connection.execute("SELECT key FROM hidden_system_rows") as cursor,
        ):
            return [row[0] for row in await cursor.fetchall()]

    async def set_hidden_system_rows(self, keys: list[str]) -> None:
        async with self.connections.open_connection() as connection:
            await connection.execute("DELETE FROM hidden_system_rows")
            await connection.executemany(
                "INSERT OR IGNORE INTO hidden_system_rows (key) VALUES (?)", [(key,) for key in keys]
            )
            await connection.commit()
