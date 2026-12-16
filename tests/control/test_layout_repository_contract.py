"""One contract for every store of the layouts of the Control page: the in-memory one and the SQLite one answer the same."""

import pytest_asyncio

from app.control.application.ports import ControlLayoutRepository
from app.control.composition import InMemoryControlLayoutRepository, SqliteControlLayoutRepository
from app.db import Database
from tests.database_registry import create_initialised_database

DESKTOP = {"order": ["move", "camera"], "spans": {"camera": 2}, "hidden": ["console"]}
PHONE = {"order": ["camera"], "spans": {}, "hidden": []}


@pytest_asyncio.fixture(params=["in_memory", "sqlite"])
async def layouts(request, tmp_path) -> ControlLayoutRepository:
    if request.param == "in_memory":
        return InMemoryControlLayoutRepository()
    database = await create_initialised_database(str(tmp_path / "contract.db"))
    return SqliteControlLayoutRepository(database)


async def test_a_device_has_no_layout_until_one_is_saved(layouts):
    assert await layouts.get_layout("desktop") is None


async def test_a_saved_layout_comes_back_unchanged(layouts):
    await layouts.save_layout("desktop", DESKTOP)
    assert await layouts.get_layout("desktop") == DESKTOP


async def test_each_device_keeps_its_own_layout(layouts):
    await layouts.save_layout("desktop", DESKTOP)
    await layouts.save_layout("phone", PHONE)
    assert (await layouts.get_layout("desktop"), await layouts.get_layout("phone")) == (DESKTOP, PHONE)


async def test_saving_again_replaces_the_layout(layouts):
    await layouts.save_layout("desktop", DESKTOP)
    await layouts.save_layout("desktop", PHONE)
    assert await layouts.get_layout("desktop") == PHONE


async def test_deleting_forgets_only_that_device(layouts):
    await layouts.save_layout("desktop", DESKTOP)
    await layouts.save_layout("phone", PHONE)
    await layouts.delete_layout("desktop")
    assert (await layouts.get_layout("desktop"), await layouts.get_layout("phone")) == (None, PHONE)


async def test_deleting_a_layout_that_is_not_there_is_fine(layouts):
    await layouts.delete_layout("desktop")
    assert await layouts.get_layout("desktop") is None


def test_the_database_no_longer_knows_the_layouts():
    assert not hasattr(Database, "get_control_layout")
    assert not hasattr(Database, "save_control_layout")
    assert not hasattr(Database, "delete_control_layout")
