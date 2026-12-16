"""The print tables of the database: made and migrated when the database starts."""

import aiosqlite

from app.sqlite_helpers import add_column_if_missing, table_has_column


async def create_print_schema(connection: aiosqlite.Connection) -> None:
    await create_print_jobs(connection)
    await create_print_photos(connection)
    await connection.commit()
    await migrate_print_jobs_columns(connection)
    await connection.commit()
    await create_print_indexes(connection)
    await connection.commit()


async def create_print_jobs(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS print_jobs (
            job_id      TEXT PRIMARY KEY,
            notes       TEXT,
            settings    TEXT,
            created_at  INTEGER NOT NULL
        )
    """)


async def create_print_photos(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS print_photos (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id      TEXT    NOT NULL,
            filename    TEXT    NOT NULL,
            source      TEXT    NOT NULL,
            captured_at INTEGER NOT NULL
        )
    """)


async def migrate_print_jobs_columns(connection: aiosqlite.Connection) -> None:
    """gcode_meta stores slicer metadata as JSON, end_time the unix time a print completed."""
    await add_column_if_missing(connection, "print_jobs", "gcode_meta", "TEXT")
    if await table_has_column(connection, "print_jobs", "tags"):
        await connection.execute("ALTER TABLE print_jobs DROP COLUMN tags")  # tags is no longer used
    await add_column_if_missing(connection, "print_jobs", "end_time", "INTEGER")


async def create_print_indexes(connection: aiosqlite.Connection) -> None:
    await connection.execute("CREATE INDEX IF NOT EXISTS idx_print_photos_job_id ON print_photos(job_id)")
