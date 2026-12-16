"""One contract for every store of the faults and the hidden rows: the in-memory one and the SQLite one answer the same."""

import inspect
from typing import Any

import pytest_asyncio

from app.db import Database
from app.health.composition import (
    InMemoryHiddenRowsRepository,
    InMemorySystemFaultRepository,
    SqliteHiddenRowsRepository,
    SqliteSystemFaultRepository,
    create_health_schema,
)
from app.health.contracts import HiddenRowsRepository, SystemFaultRepository
from app.main import app
from app.ports import DatabasePort
from tests.database_registry import create_initialised_database

FAULT: dict[str, Any] = {
    "key": "host.under_voltage",
    "severity": "error",
    "source": "Host",
    "title": "Under-voltage",
    "detail": "",
}
OTHER_FAULT: dict[str, Any] = {**FAULT, "key": "klipper.shutdown", "source": "Klipper", "title": "Shutdown"}


@pytest_asyncio.fixture(params=["in_memory", "sqlite"])
async def faults(request, tmp_path) -> SystemFaultRepository:
    if request.param == "in_memory":
        return InMemorySystemFaultRepository()
    database = await create_initialised_database(str(tmp_path / "contract.db"))
    return SqliteSystemFaultRepository(database)


@pytest_asyncio.fixture(params=["in_memory", "sqlite"])
async def hidden_rows(request, tmp_path) -> HiddenRowsRepository:
    if request.param == "in_memory":
        return InMemoryHiddenRowsRepository()
    database = await create_initialised_database(str(tmp_path / "contract.db"))
    return SqliteHiddenRowsRepository(database)


async def record_faults_that_come_and_go(faults: SystemFaultRepository, count: int) -> None:
    for moment in range(count):
        await faults.record_system_faults([FAULT], now=moment * 10)
        await faults.record_system_faults([], now=moment * 10 + 1)


async def first_seen_of(faults: SystemFaultRepository, **options: int) -> list[int]:
    return [fault["first_seen"] for fault in await faults.list_system_faults(**options)]


async def test_there_are_no_faults_at_first(faults):
    assert await faults.list_system_faults() == []


async def test_a_new_fault_is_stored_as_active(faults):
    await faults.record_system_faults([FAULT], now=100)
    [stored] = await faults.list_system_faults()
    assert stored == {**FAULT, "id": 1, "first_seen": 100, "last_seen": 100, "cleared_at": None}


async def test_a_fault_that_stays_is_one_row_with_a_later_last_seen(faults):
    await faults.record_system_faults([FAULT], now=100)
    await faults.record_system_faults([FAULT], now=130)
    [stored] = await faults.list_system_faults()
    assert (stored["first_seen"], stored["last_seen"]) == (100, 130)


async def test_a_fault_that_stays_takes_the_new_detail_and_keeps_its_title(faults):
    await faults.record_system_faults([FAULT], now=100)
    await faults.record_system_faults([{**FAULT, "detail": "still low", "title": "Other"}], now=130)
    [stored] = await faults.list_system_faults()
    assert (stored["detail"], stored["title"]) == ("still low", "Under-voltage")


async def test_a_fault_that_is_gone_is_cleared(faults):
    await faults.record_system_faults([FAULT], now=100)
    await faults.record_system_faults([], now=160)
    [stored] = await faults.list_system_faults()
    assert stored["cleared_at"] == 160


async def test_only_the_fault_that_is_gone_is_cleared(faults):
    await faults.record_system_faults([FAULT, OTHER_FAULT], now=100)
    await faults.record_system_faults([OTHER_FAULT], now=160)
    stored = {fault["key"]: fault["cleared_at"] for fault in await faults.list_system_faults()}
    assert stored == {"host.under_voltage": 160, "klipper.shutdown": None}


async def test_a_cleared_fault_keeps_the_moment_it_was_cleared(faults):
    await faults.record_system_faults([FAULT], now=100)
    await faults.record_system_faults([], now=160)
    await faults.record_system_faults([], now=190)
    [stored] = await faults.list_system_faults()
    assert (stored["last_seen"], stored["cleared_at"]) == (100, 160)


async def test_a_fault_that_comes_back_is_a_new_row_newest_first(faults):
    await faults.record_system_faults([FAULT], now=100)
    await faults.record_system_faults([], now=160)
    await faults.record_system_faults([FAULT], now=200)
    newest, oldest = await faults.list_system_faults()
    assert (newest["first_seen"], newest["cleared_at"]) == (200, None)
    assert (oldest["first_seen"], oldest["cleared_at"]) == (100, 160)


async def test_faults_of_the_same_moment_list_the_last_stored_first(faults):
    await faults.record_system_faults([FAULT, OTHER_FAULT], now=100)
    assert [fault["key"] for fault in await faults.list_system_faults()] == ["klipper.shutdown", "host.under_voltage"]


async def test_the_list_holds_at_most_the_limit_of_newest_faults(faults):
    await record_faults_that_come_and_go(faults, 5)
    assert await first_seen_of(faults, limit=3) == [40, 30, 20]


async def test_the_list_holds_a_hundred_faults_without_a_limit(faults):
    await record_faults_that_come_and_go(faults, 101)
    assert len(await faults.list_system_faults()) == 100


async def test_only_the_newest_faults_are_kept(faults):
    await record_faults_that_come_and_go(faults, 5)
    await faults.prune_system_faults(keep=2)
    assert await first_seen_of(faults) == [40, 30]


async def test_pruning_never_removes_an_open_fault(faults):
    await faults.record_system_faults([OTHER_FAULT], now=0)
    for moment in (10, 20):
        await faults.record_system_faults([OTHER_FAULT, FAULT], now=moment)
        await faults.record_system_faults([OTHER_FAULT], now=moment + 1)
    await faults.prune_system_faults(keep=1)
    assert await first_seen_of(faults) == [20, 0]


async def test_no_rows_are_hidden_at_first(hidden_rows):
    assert await hidden_rows.list_hidden_system_rows() == []


async def test_hidden_rows_are_saved_and_replaced(hidden_rows):
    await hidden_rows.set_hidden_system_rows(["host.uptime", "fans"])
    assert sorted(await hidden_rows.list_hidden_system_rows()) == ["fans", "host.uptime"]
    await hidden_rows.set_hidden_system_rows(["motion"])
    assert await hidden_rows.list_hidden_system_rows() == ["motion"]


async def test_a_row_that_is_hidden_twice_is_stored_once(hidden_rows):
    await hidden_rows.set_hidden_system_rows(["fans", "fans"])
    assert await hidden_rows.list_hidden_system_rows() == ["fans"]


async def test_the_health_schema_step_keeps_the_rows_of_an_existing_database(tmp_path):
    database = await create_initialised_database(str(tmp_path / "twice.db"), schema_steps=(create_health_schema,))
    await SqliteSystemFaultRepository(database).record_system_faults([FAULT], now=100)
    await SqliteHiddenRowsRepository(database).set_hidden_system_rows(["fans"])
    await database.initialise()
    assert await first_seen_of(SqliteSystemFaultRepository(database)) == [100]
    assert await SqliteHiddenRowsRepository(database).list_hidden_system_rows() == ["fans"]


async def test_the_app_keeps_the_faults_and_the_hidden_rows_in_sqlite(database):
    assert isinstance(app.state.system_fault_repository, SqliteSystemFaultRepository)
    assert isinstance(app.state.hidden_rows_repository, SqliteHiddenRowsRepository)


def test_neither_the_database_nor_its_port_knows_the_faults_or_the_hidden_rows():
    names = [name for name, _ in inspect.getmembers(Database) + inspect.getmembers(DatabasePort)]
    assert [name for name in names if "system_fault" in name or "hidden_system" in name] == []
