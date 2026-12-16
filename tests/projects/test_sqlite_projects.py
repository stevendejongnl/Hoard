"""What only the SQLite repository does: it keeps the rows in the tables of the database."""

from app.db import Database
from app.projects.infrastructure.sqlite_projects import SqliteProjectRepository
from tests.database_registry import create_initialised_database


async def count_rows(database: Database, table: str) -> int:
    async with database.open_connection() as connection, connection.execute(f"SELECT COUNT(*) FROM {table}") as cursor:
        row = await cursor.fetchone()
        assert row is not None
        return row[0]


async def test_the_children_of_a_deleted_project_leave_the_tables(tmp_path):
    database = await create_initialised_database(str(tmp_path / "cascade.db"))
    repository = SqliteProjectRepository(database)
    project = await repository.create_project("Benchy")
    file = await repository.add_project_file(project["id"], "gcode", "a.gcode", None)
    await repository.add_project_link(project["id"], "https://example.com/a", None)
    await repository.add_project_print(project["id"], file["id"], "job1", 100.0, 10.0, 1.0)

    await repository.delete_project(project["id"])

    assert [await count_rows(database, table) for table in ("project_files", "project_links", "project_prints")] == [
        0,
        0,
        0,
    ]


async def test_the_metadata_of_a_link_is_stored_as_json_and_unreadable_json_reads_as_none(tmp_path):
    database = await create_initialised_database(str(tmp_path / "meta.db"))
    repository = SqliteProjectRepository(database)
    project = await repository.create_project("Benchy")
    link = await repository.add_project_link(project["id"], "https://example.com/a", None)
    await repository.set_link_meta(link["id"], {"title": "A"})
    async with database.open_connection() as connection:
        await connection.execute("UPDATE project_links SET meta = ? WHERE id = ?", ("not json", link["id"]))
        await connection.commit()

    stored = await repository.get_project(project["id"])

    assert stored is not None
    assert [row["meta"] for row in stored["links"]] == [None]
