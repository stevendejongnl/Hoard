import asyncio

import aiosqlite
import pytest

from app.db import Database
from app.spools.composition import SqliteSpoolRepository
from tests.database_registry import create_initialised_database

SPOOL = {
    "brand": "eSUN",
    "material": "PLA",
    "color": "Black",
    "color_hex": None,
    "notes": None,
    "cost_per_gram": 0.012,
    "initial_weight_g": 1000,
    "current_weight_g": 612,
}
INSERT_SPOOL = (
    "INSERT INTO spools (brand, material, color, cost_per_gram, initial_weight_g, current_weight_g, created_at) "
    "VALUES ('Prusament', 'PETG', 'Orange', 0.03, 1000, 1000, 1)"
)


class RecordingConnect:
    """Opens real connections and remembers how often it was asked."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, path: str, **options):
        self.calls.append((path, options))
        return aiosqlite.connect(path, **options)


async def create_database(tmp_path, connect=aiosqlite.connect) -> Database:
    created = await create_initialised_database(str(tmp_path / "connection.db"), connect=connect)
    return created


async def brands(database: Database) -> list[str]:
    return [spool["brand"] for spool in await SqliteSpoolRepository(database).list_spools()]


async def test_many_queries_share_one_connection(tmp_path):
    connect = RecordingConnect()
    database = await create_database(tmp_path, connect)
    connect.calls.clear()
    try:
        await SqliteSpoolRepository(database).create_spool(SPOOL)
        await SqliteSpoolRepository(database).list_spools()
        await SqliteSpoolRepository(database).list_spools()
        assert len(connect.calls) == 1
    finally:
        await database.close()


async def test_a_unit_of_work_can_call_the_database_again_without_a_deadlock(tmp_path):
    database = await create_database(tmp_path)
    try:
        async with database.open_connection():
            await asyncio.wait_for(SqliteSpoolRepository(database).create_spool(SPOOL), timeout=3)
        assert await brands(database) == ["eSUN"]
    finally:
        await database.close()


async def test_a_failing_write_is_rolled_back(tmp_path):
    database = await create_database(tmp_path)
    try:
        with pytest.raises(RuntimeError):
            async with database.open_connection() as connection:
                await connection.execute(INSERT_SPOOL)
                raise RuntimeError("write failed")
        assert await brands(database) == []
    finally:
        await database.close()


async def test_a_write_that_was_not_committed_does_not_reach_the_next_unit_of_work(tmp_path):
    database = await create_database(tmp_path)
    try:
        async with database.open_connection() as connection:
            await connection.execute(INSERT_SPOOL)
        await SqliteSpoolRepository(database).create_spool(SPOOL)
        assert await brands(database) == ["eSUN"]
    finally:
        await database.close()


async def test_a_rollback_does_not_undo_the_write_of_another_writer(tmp_path):
    database = await create_database(tmp_path)

    async def failing_writer() -> None:
        async with database.open_connection() as connection:
            await connection.execute(INSERT_SPOOL)
            await asyncio.sleep(0.05)
            raise RuntimeError("write failed")

    async def committing_writer() -> None:
        await asyncio.sleep(0.01)
        await SqliteSpoolRepository(database).create_spool(SPOOL)

    try:
        results = await asyncio.gather(failing_writer(), committing_writer(), return_exceptions=True)
        assert isinstance(results[0], RuntimeError)
        assert await brands(database) == ["eSUN"]
    finally:
        await database.close()


async def test_many_concurrent_writers_all_write(tmp_path):
    database = await create_database(tmp_path)
    try:
        await asyncio.gather(*(SqliteSpoolRepository(database).create_spool(SPOOL) for _ in range(25)))
        assert len(await SqliteSpoolRepository(database).list_spools()) == 25
    finally:
        await database.close()


async def test_a_connection_has_foreign_keys_on_and_rows_with_names(tmp_path):
    database = await create_database(tmp_path)
    try:
        async with database.open_connection() as connection, connection.execute("PRAGMA foreign_keys") as cursor:
            assert (await cursor.fetchone())[0] == 1
        assert connection.row_factory is aiosqlite.Row
    finally:
        await database.close()


async def test_close_closes_the_connection_and_a_later_query_opens_a_new_one(tmp_path):
    connect = RecordingConnect()
    database = await create_database(tmp_path, connect)
    await SqliteSpoolRepository(database).create_spool(SPOOL)
    await database.close()
    await database.close()
    assert await brands(database) == ["eSUN"]
    await database.close()
