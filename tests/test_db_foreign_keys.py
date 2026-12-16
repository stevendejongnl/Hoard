import aiosqlite

from app.db import Database
from app.projects.composition import SqliteProjectRepository
from tests.database_registry import create_initialised_database


async def count_rows(database: Database, table: str) -> int:
    async with database.open_connection() as connection, connection.execute(f"SELECT COUNT(*) FROM {table}") as cursor:
        row = await cursor.fetchone()
        assert row is not None
        return row[0]


async def create_project_with_children(database: Database) -> tuple[dict, dict]:
    repository = SqliteProjectRepository(database)
    project = await repository.create_project("Benchy")
    project_file = await repository.add_project_file(project["id"], "gcode", "a.gcode", None)
    await repository.add_project_link(project["id"], "https://example.com/a", None)
    await repository.add_project_print(project["id"], project_file["id"], "job1", 100.0, 10.0, 1.0)
    return project, project_file


async def test_every_connection_enforces_foreign_keys(tmp_path):
    database = await create_initialised_database(str(tmp_path / "pragma.db"))
    async with database.open_connection() as connection, connection.execute("PRAGMA foreign_keys") as cursor:
        row = await cursor.fetchone()
    assert row is not None
    assert row[0] == 1


async def test_a_connection_opens_through_the_injected_connect_and_keeps_its_row_factory(tmp_path):
    database = await create_initialised_database(str(tmp_path / "factory.db"))
    async with database.open_connection() as connection:
        connection.row_factory = aiosqlite.Row
        async with connection.execute("SELECT 1 AS one") as cursor:
            row = await cursor.fetchone()
    assert row is not None
    assert row["one"] == 1


async def test_initialising_removes_rows_that_an_earlier_delete_left_behind(tmp_path):
    path = str(tmp_path / "orphans.db")
    database = await create_initialised_database(path)
    project, _ = await create_project_with_children(database)
    async with aiosqlite.connect(path) as raw_connection:
        await raw_connection.execute("DELETE FROM projects WHERE id = ?", (project["id"],))
        await raw_connection.commit()

    await database.initialise()

    assert await count_rows(database, "project_files") == 0
    assert await count_rows(database, "project_links") == 0
    assert await count_rows(database, "project_prints") == 0
