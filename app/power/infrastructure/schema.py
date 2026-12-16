"""The power tables of the database: made when the database starts."""

import aiosqlite


async def create_power_schema(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS auto_power_off_settings (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
