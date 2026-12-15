"""Looking up one spool and listing the print-to-spool links, on a real SQLite file."""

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
    database = await create_initialised_database(str(tmp_path / "lookup.db"))
    return database


async def test_one_spool_is_found_by_its_id(tmp_path):
    database = await create_database(tmp_path)
    first = await database.create_spool(SPOOL)
    await database.create_spool({**SPOOL, "brand": "Prusament"})
    found = await database.get_spool(first["id"])
    assert found is not None and found["brand"] == "eSUN"


async def test_a_spool_that_does_not_exist_is_not_found(tmp_path):
    database = await create_database(tmp_path)
    assert await database.get_spool(404) is None


async def test_the_links_between_prints_and_spools_are_listed(tmp_path):
    database = await create_database(tmp_path)
    spool = await database.create_spool(SPOOL)
    await database.link_print_spool("job-1", spool["id"], 12.5)
    assert await database.list_print_spools() == [{"job_id": "job-1", "spool_id": spool["id"], "filament_used_g": 12.5}]
