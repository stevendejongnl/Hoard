"""The health tables of the database: made when the database starts."""

import aiosqlite


async def create_health_schema(connection: aiosqlite.Connection) -> None:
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
        CREATE TABLE IF NOT EXISTS hidden_system_rows (
            key TEXT PRIMARY KEY
        )
    """)
