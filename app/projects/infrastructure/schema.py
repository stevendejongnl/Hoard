"""The project tables of the database: made, and brought up to date, when the database starts."""

import aiosqlite

from app.sqlite_helpers import add_column_if_missing


async def create_projects(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT    NOT NULL,
            notes      TEXT,
            created_at INTEGER NOT NULL
        )
    """)


async def create_project_files(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS project_files (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            type       TEXT    NOT NULL,
            filename   TEXT    NOT NULL,
            label      TEXT
        )
    """)


async def project_files_has_type_check(connection: aiosqlite.Connection) -> bool:
    async with connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='project_files'"
    ) as cursor:
        row = await cursor.fetchone()
    return bool(row and "CHECK" in (row[0] or ""))


async def drop_project_files_type_check(connection: aiosqlite.Connection) -> None:
    """Migrate project_files to drop the CHECK constraint so any file extension is allowed."""
    if not await project_files_has_type_check(connection):
        return
    await connection.commit()
    await connection.execute("BEGIN")
    await connection.execute("DROP TABLE IF EXISTS project_files_new")
    await connection.execute("""
        CREATE TABLE project_files_new (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            type       TEXT    NOT NULL,
            filename   TEXT    NOT NULL,
            label      TEXT
        )
    """)
    await connection.execute(
        "INSERT INTO project_files_new (id, project_id, type, filename, label) "
        "SELECT id, project_id, type, filename, label FROM project_files"
    )
    await connection.execute("DROP TABLE project_files")
    await connection.execute("ALTER TABLE project_files_new RENAME TO project_files")
    await connection.commit()


async def create_project_links(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS project_links (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            url        TEXT    NOT NULL,
            label      TEXT
        )
    """)


async def add_enrichment_columns(connection: aiosqlite.Connection) -> None:
    await add_column_if_missing(connection, "project_links", "meta", "TEXT")
    await add_column_if_missing(connection, "projects", "cover_url", "TEXT")
    await add_column_if_missing(connection, "projects", "cover_link_id", "INTEGER")


async def create_project_prints(connection: aiosqlite.Connection) -> None:
    await connection.execute("""
        CREATE TABLE IF NOT EXISTS project_prints (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id      INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            project_file_id INTEGER REFERENCES project_files(id) ON DELETE SET NULL,
            job_id          TEXT    NOT NULL,
            duration_s      REAL,
            filament_g      REAL,
            cost_total      REAL,
            UNIQUE(project_id, job_id)
        )
    """)
    await connection.execute("CREATE INDEX IF NOT EXISTS idx_project_prints_job_id ON project_prints(job_id)")


async def remove_orphan_project_rows(connection: aiosqlite.Connection) -> None:
    """Rows that stayed behind while foreign keys were off: children of a project or file that is gone."""
    for table in ("project_files", "project_links", "project_prints"):
        await connection.execute(f"DELETE FROM {table} WHERE project_id NOT IN (SELECT id FROM projects)")
    await connection.execute(
        "UPDATE project_prints SET project_file_id = NULL "
        "WHERE project_file_id IS NOT NULL AND project_file_id NOT IN (SELECT id FROM project_files)"
    )


async def create_project_schema(connection: aiosqlite.Connection) -> None:
    await create_projects(connection)
    await create_project_files(connection)
    await drop_project_files_type_check(connection)
    await create_project_links(connection)
    await add_enrichment_columns(connection)
    await connection.commit()
    await create_project_prints(connection)
    await remove_orphan_project_rows(connection)
    await connection.commit()
