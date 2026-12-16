"""The spool tables are made by the schema step of the spools context, and the database holds no spool query."""

import inspect

from app.db import Database
from app.ports import DatabasePort
from app.spools.composition import create_spool_schema
from tests.database_registry import track_database


async def table_names(database: Database) -> set[str]:
    async with (
        database.open_connection() as connection,
        connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'") as cursor,
    ):
        return {row[0] for row in await cursor.fetchall()}


async def test_the_database_makes_the_spool_tables_by_default(tmp_path):
    database = track_database(Database(str(tmp_path / "default.db")))
    await database.initialise()

    assert {"spools", "print_spools"} <= await table_names(database)


async def test_the_database_runs_the_schema_steps_it_is_given(tmp_path):
    made: list[str] = []

    async def record_step(connection) -> None:
        made.append("step")

    database = track_database(Database(str(tmp_path / "steps.db"), schema_steps=(record_step,)))
    await database.initialise()

    assert made == ["step"]
    assert "spools" not in await table_names(database)


async def test_the_spool_schema_step_can_run_twice(tmp_path):
    database = track_database(Database(str(tmp_path / "twice.db"), schema_steps=(create_spool_schema,)))
    await database.initialise()
    await database.initialise()

    assert {"spools", "print_spools"} <= await table_names(database)


def test_neither_the_database_nor_its_port_has_a_spool_query():
    names = [name for name, _ in inspect.getmembers(Database) + inspect.getmembers(DatabasePort)]
    assert [name for name in names if "spool" in name] == []
