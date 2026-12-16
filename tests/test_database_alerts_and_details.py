"""The detection alert queries of the database, run on a real SQLite file."""

from app.db import Database
from tests.database_registry import create_initialised_database


async def create_database(tmp_path) -> Database:
    database = await create_initialised_database(str(tmp_path / "charges.db"))
    return database


async def add_alerts(database: Database, count: int) -> list[int]:
    return [await database.add_detection_alert(1000 + index, f"{index}.jpg", 0.9, []) for index in range(count)]


async def test_pruning_alerts_keeps_the_newest_and_reports_the_ones_that_went(tmp_path):
    database = await create_database(tmp_path)
    identifiers = await add_alerts(database, 5)

    removed = await database.delete_detection_alerts_beyond(2)

    assert sorted(removed) == identifiers[:3]
    remaining = [alert["id"] for alert in await database.list_detection_alerts()]
    assert sorted(remaining) == identifiers[3:]


async def test_pruning_alerts_below_the_limit_removes_nothing(tmp_path):
    database = await create_database(tmp_path)
    identifiers = await add_alerts(database, 2)

    assert await database.delete_detection_alerts_beyond(5) == []
    assert len(await database.list_detection_alerts()) == len(identifiers)
