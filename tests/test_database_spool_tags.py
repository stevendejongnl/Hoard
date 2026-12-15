"""Two spools cannot share a tag: the database says so with its own error, not with the driver's."""

import pytest

from app.db import Database
from app.spools.contracts import DuplicateSpoolTagError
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
    "tag_id": "tag-1",
}


async def create_database(tmp_path) -> Database:
    database = await create_initialised_database(str(tmp_path / "tags.db"))
    return database


async def test_a_second_spool_with_the_same_tag_is_refused(tmp_path):
    database = await create_database(tmp_path)
    await database.create_spool(SPOOL)

    with pytest.raises(DuplicateSpoolTagError):
        await database.create_spool(SPOOL)


async def test_a_spool_cannot_take_the_tag_of_another_spool(tmp_path):
    database = await create_database(tmp_path)
    await database.create_spool(SPOOL)
    other = await database.create_spool({**SPOOL, "tag_id": "tag-2"})

    with pytest.raises(DuplicateSpoolTagError):
        await database.update_spool(other["id"], {"tag_id": "tag-1"})
