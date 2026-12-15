"""The weight and detection queries of the database, run on a real SQLite file."""

from app.db import Database
from tests.database_registry import create_initialised_database

SPOOL = {
    "brand": "eSUN",
    "material": "PLA",
    "color": "Black",
    "color_hex": None,
    "notes": None,
    "cost_per_gram": 0.012,
    "initial_weight_g": 1000,
    "current_weight_g": 100,
}


async def create_database(tmp_path) -> Database:
    database = await create_initialised_database(str(tmp_path / "charges.db"))
    return database


async def weight_of(database: Database, spool_id: int) -> float:
    spools = await database.list_spools()
    return next(spool["current_weight_g"] for spool in spools if spool["id"] == spool_id)


async def test_a_print_is_charged_once_even_when_asked_twice(tmp_path):
    database = await create_database(tmp_path)
    spool = await database.create_spool(SPOOL)
    await database.note_print_start("job1", spool["id"])

    assert await database.charge_print("job1", 30.0) is True
    assert await database.charge_print("job1", 30.0) is False
    assert await weight_of(database, spool["id"]) == 70.0


async def test_a_print_that_was_never_started_is_not_charged(tmp_path):
    database = await create_database(tmp_path)
    spool = await database.create_spool(SPOOL)

    assert await database.charge_print("unknown", 30.0) is False
    assert await weight_of(database, spool["id"]) == 100.0


async def test_a_charge_never_takes_a_spool_below_zero(tmp_path):
    database = await create_database(tmp_path)
    spool = await database.create_spool({**SPOOL, "current_weight_g": 5})
    await database.note_print_start("job1", spool["id"])

    await database.charge_print("job1", 20.0)

    assert await weight_of(database, spool["id"]) == 0
    assert (await database.get_print_spool("job1"))["charged_g"] == 5


async def test_a_print_that_has_a_spool_already_keeps_it_when_started_again(tmp_path):
    database = await create_database(tmp_path)
    first = await database.create_spool(SPOOL)
    second = await database.create_spool(SPOOL)
    await database.note_print_start("job1", first["id"])
    await database.note_print_start("job1", second["id"])

    assert (await database.get_print_spool("job1"))["spool_id"] == first["id"]


async def test_linking_a_charged_print_to_another_spool_moves_the_filament_along(tmp_path):
    database = await create_database(tmp_path)
    first = await database.create_spool(SPOOL)
    second = await database.create_spool(SPOOL)
    await database.note_print_start("job1", first["id"])
    await database.charge_print("job1", 30.0)

    await database.link_print_spool("job1", second["id"], 30.0)

    assert await weight_of(database, first["id"]) == 100.0
    assert await weight_of(database, second["id"]) == 70.0
    assert (await database.get_print_spool("job1"))["spool_id"] == second["id"]


async def test_linking_a_charged_print_to_the_same_spool_changes_no_weight(tmp_path):
    database = await create_database(tmp_path)
    spool = await database.create_spool(SPOOL)
    await database.note_print_start("job1", spool["id"])
    await database.charge_print("job1", 30.0)

    await database.link_print_spool("job1", spool["id"], 30.0)

    assert await weight_of(database, spool["id"]) == 70.0


async def test_linking_a_print_that_was_not_charged_leaves_the_weights_alone(tmp_path):
    database = await create_database(tmp_path)
    first = await database.create_spool(SPOOL)
    second = await database.create_spool(SPOOL)

    await database.link_print_spool("job1", first["id"], 12.5)
    await database.link_print_spool("job1", second["id"], 12.5)

    assert await weight_of(database, first["id"]) == 100.0
    assert await weight_of(database, second["id"]) == 100.0


async def test_a_spool_with_a_print_cannot_be_deleted_and_one_without_can(tmp_path):
    database = await create_database(tmp_path)
    used = await database.create_spool(SPOOL)
    unused = await database.create_spool(SPOOL)
    await database.link_print_spool("job1", used["id"], 1.0)

    assert await database.delete_spool(used["id"]) is False
    assert await database.delete_spool(unused["id"]) is True
    assert [spool["id"] for spool in await database.list_spools()] == [used["id"]]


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


async def test_print_detail_counts_tell_notes_from_photos_per_job(tmp_path):
    database = await create_database(tmp_path)
    await database.get_or_create_print_job("with-detail")
    await database.add_print_photo("with-detail", "a.jpg", "upload")
    await database.add_print_photo("with-detail", "b.jpg", "upload")
    await database.add_print_photo("photos-only", "c.jpg", "upload")

    counts = await database.get_print_detail_counts(["with-detail", "photos-only", "nothing"])

    assert counts == {
        "with-detail": {"has_detail": True, "photo_count": 2},
        "photos-only": {"has_detail": False, "photo_count": 1},
        "nothing": {"has_detail": False, "photo_count": 0},
    }


async def test_print_detail_counts_of_no_jobs_is_empty(tmp_path):
    database = await create_database(tmp_path)
    assert await database.get_print_detail_counts([]) == {}
