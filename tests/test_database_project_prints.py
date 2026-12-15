"""The reads and writes of the print rows of a project, run on a real SQLite file."""

from app.db import Database
from tests.database_registry import create_initialised_database


async def create_database(tmp_path) -> Database:
    database = await create_initialised_database(str(tmp_path / "project-prints.db"))
    return database


async def test_a_print_is_linked_only_to_the_project_it_was_added_to(tmp_path):
    database = await create_database(tmp_path)
    first = await database.create_project("First")
    second = await database.create_project("Second")
    await database.add_project_print(first["id"], None, "job1", 1.0, 1.0, 1.0)

    assert await database.is_print_linked_to_project(first["id"], "job1") is True
    assert await database.is_print_linked_to_project(second["id"], "job1") is False
    assert await database.is_print_linked_to_project(first["id"], "job2") is False


async def test_the_stats_of_a_linked_print_are_replaced(tmp_path):
    database = await create_database(tmp_path)
    project = await database.create_project("Lamp")
    other = await database.create_project("Other")
    await database.add_project_print(project["id"], None, "job1", 1.0, 1.0, 1.0)
    await database.add_project_print(other["id"], None, "job1", 5.0, 5.0, 5.0)

    await database.update_project_print_stats(project["id"], "job1", 10.0, 20.0, 30.0)

    prints = (await database.get_project(project["id"]))["prints"]
    assert [(row["duration_s"], row["filament_g"], row["cost_total"]) for row in prints] == [(10.0, 20.0, 30.0)]
    untouched = (await database.get_project(other["id"]))["prints"]
    assert [(row["duration_s"], row["filament_g"], row["cost_total"]) for row in untouched] == [(5.0, 5.0, 5.0)]
