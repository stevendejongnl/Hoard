"""The control tables of the database: made when the database starts."""

import aiosqlite


async def create_control_schema(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS control_layouts (
            device TEXT PRIMARY KEY,
            layout TEXT NOT NULL
        )
    """)
