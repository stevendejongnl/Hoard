"""One contract for every store of the auto power-off settings: the in-memory one and the SQLite one answer the same."""

import pytest_asyncio

from app.power.application.ports import AutoPowerOffSettingsStore
from app.power.infrastructure.in_memory_auto_power_off_settings import InMemoryAutoPowerOffSettingsStore
from app.power.infrastructure.sqlite_auto_power_off_settings import SqliteAutoPowerOffSettingsStore
from tests.database_registry import create_initialised_database


@pytest_asyncio.fixture(params=["in_memory", "sqlite"])
async def store(request, tmp_path) -> AutoPowerOffSettingsStore:
    if request.param == "in_memory":
        return InMemoryAutoPowerOffSettingsStore()
    database = await create_initialised_database(str(tmp_path / "contract.db"))
    return SqliteAutoPowerOffSettingsStore(database)


async def test_a_new_store_holds_no_values(store):
    assert await store.load_values() == {}


async def test_saved_values_come_back_with_their_types(store):
    await store.save_values({"enabled": False, "idle_minutes": 45})
    assert await store.load_values() == {"enabled": False, "idle_minutes": 45}


async def test_a_later_save_changes_only_the_values_it_names(store):
    await store.save_values({"enabled": False, "idle_minutes": 45})
    await store.save_values({"idle_minutes": 20})
    assert await store.load_values() == {"enabled": False, "idle_minutes": 20}


async def test_saving_no_values_changes_nothing(store):
    await store.save_values({})
    assert await store.load_values() == {}
