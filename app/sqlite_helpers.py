"""Small helpers for SQLite code that more than one module uses."""

from typing import Any

import aiosqlite


async def table_has_column(connection: aiosqlite.Connection, table: str, column: str) -> bool:
    async with connection.execute(f"PRAGMA table_info({table})") as cursor:
        rows = await cursor.fetchall()
    return any(row[1] == column for row in rows)


async def add_column_if_missing(connection: aiosqlite.Connection, table: str, column: str, definition: str) -> None:
    if await table_has_column(connection, table, column):
        return
    await connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


async def fetch_inserted_row(connection: aiosqlite.Connection, table: str, row_id: int | None) -> dict[str, Any]:
    """The row an insert made, read back by its id. A row that is missing is an error, also under python -O."""
    async with connection.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)) as cursor:
        row = await cursor.fetchone()
    if row is None:
        raise LookupError(f"The row that was inserted into {table} is gone")
    return dict(row)


def escape_like(text: str) -> str:
    """The text with the wildcards of LIKE made plain, for use with ESCAPE '\\'."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
