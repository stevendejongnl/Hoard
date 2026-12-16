import aiosqlite

from app import db
from app.db import Database
from app.routes.dependencies import provide_spool_repository
from app.spools.composition import SqliteSpoolRepository
from tests.database_registry import create_initialised_database, track_database
from tests.route_fakes import override_provider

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


async def create_database(tmp_path, name: str) -> Database:
    database = await create_initialised_database(str(tmp_path / name))
    return database


class RecordingConnect:
    """Opens real connections and remembers how they were asked for."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, path: str, **options):
        self.calls.append((path, options))
        return aiosqlite.connect(path, **options)


async def test_two_databases_do_not_see_each_others_rows(tmp_path):
    first = await create_database(tmp_path, "first.db")
    second = await create_database(tmp_path, "second.db")
    await SqliteSpoolRepository(first).create_spool(SPOOL)
    assert [spool["brand"] for spool in await SqliteSpoolRepository(first).list_spools()] == ["eSUN"]
    assert await SqliteSpoolRepository(second).list_spools() == []


async def test_a_query_opens_its_connection_through_the_injected_connect_with_the_timeout(tmp_path):
    await create_database(tmp_path, "injected.db")
    connect = RecordingConnect()
    database = track_database(Database(str(tmp_path / "injected.db"), connect=connect, timeout=2.5))
    await SqliteSpoolRepository(database).list_spools()
    assert [(path, options["timeout"]) for path, options in connect.calls] == [(str(tmp_path / "injected.db"), 2.5)]


async def test_a_route_reads_from_the_database_that_is_injected(client, provider_overrides, tmp_path):
    other = await create_database(tmp_path, "other.db")
    await SqliteSpoolRepository(other).create_spool(SPOOL)
    override_provider(provider_overrides, provide_spool_repository, SqliteSpoolRepository(other))
    response = await client.get("/api/spools")
    assert [spool["brand"] for spool in response.json()] == ["eSUN"]


async def test_the_database_module_keeps_no_database_of_its_own():
    assert not hasattr(db, "default_database")
    assert not hasattr(db, "init_db")
    assert not hasattr(db, "list_spools")
