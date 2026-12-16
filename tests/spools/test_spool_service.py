"""The use cases of the spools context, on a fake repository, a fake cache and a recording spawner."""

import pytest

from app.spools.application.service import SpoolService
from app.spools.domain.changes import NoSpoolChangesError
from app.spools.domain.errors import (
    DuplicateSpoolTagError,
    SpoolInUseError,
    SpoolNotFoundError,
    SpoolTagNotFoundError,
)
from tests.spools.spool_fakes import CountingSpoolRepository, FakeSpoolCache, RecordingSpawner

SPOOL = {"brand": "eSUN", "material": "PLA", "color": "Black", "cost_per_gram": 0.012, "tag_id": None}


class Fixture:
    def __init__(self) -> None:
        self.repository = CountingSpoolRepository()
        self.cache = FakeSpoolCache()
        self.spawner = RecordingSpawner()
        self.recalculated: list[int] = []
        self.service = SpoolService(self.repository, self.cache, self.recalculate, self.spawner)

    async def recalculate(self, spool_id: int) -> None:
        self.recalculated.append(spool_id)


@pytest.fixture
def fixture() -> Fixture:
    return Fixture()


async def test_the_list_comes_from_the_cache_after_the_first_read(fixture: Fixture):
    await fixture.service.create_spool(SPOOL)
    await fixture.service.list_spools()
    await fixture.service.list_spools()
    assert fixture.repository.listed == 1


async def test_a_new_spool_clears_the_cached_list(fixture: Fixture):
    await fixture.service.list_spools()
    await fixture.service.create_spool(SPOOL)
    assert len(await fixture.service.list_spools()) == 1


async def test_a_spool_is_found_by_its_tag(fixture: Fixture):
    created = await fixture.service.create_spool({**SPOOL, "tag_id": "tag-1"})
    assert await fixture.service.find_spool_by_tag("tag-1") == created


async def test_a_tag_nobody_has_is_an_error(fixture: Fixture):
    with pytest.raises(SpoolTagNotFoundError):
        await fixture.service.find_spool_by_tag("nothing")


async def test_a_tag_in_use_is_refused_on_create(fixture: Fixture):
    await fixture.service.create_spool({**SPOOL, "tag_id": "tag-1"})
    with pytest.raises(DuplicateSpoolTagError):
        await fixture.service.create_spool({**SPOOL, "tag_id": "tag-1"})


async def test_an_update_changes_the_given_fields_and_clears_both_caches(fixture: Fixture):
    spool = await fixture.service.create_spool(SPOOL)
    updated = await fixture.service.update_spool(spool["id"], {"notes": "dry", "brand": None})
    assert (updated["notes"], updated["brand"]) == ("dry", "eSUN")
    assert "spools:list" in fixture.cache.invalidated
    assert fixture.cache.invalidated_prefixes == ["history:"]


async def test_an_update_without_fields_is_an_error(fixture: Fixture):
    spool = await fixture.service.create_spool(SPOOL)
    with pytest.raises(NoSpoolChangesError):
        await fixture.service.update_spool(spool["id"], {"notes": None})


async def test_an_unknown_spool_cannot_be_updated(fixture: Fixture):
    with pytest.raises(SpoolNotFoundError):
        await fixture.service.update_spool(99, {"notes": "x"})


async def test_a_new_price_recalculates_the_prints_of_the_spool_in_the_background(fixture: Fixture):
    spool = await fixture.service.create_spool(SPOOL)
    await fixture.service.update_spool(spool["id"], {"cost_per_gram": 0.05})
    assert fixture.spawner.names == ["spool price recalculation"]
    assert fixture.recalculated == []
    await fixture.spawner.finish_all()
    assert fixture.recalculated == [spool["id"]]


async def test_another_change_does_not_recalculate(fixture: Fixture):
    spool = await fixture.service.create_spool(SPOOL)
    await fixture.service.update_spool(spool["id"], {"notes": "dry"})
    assert fixture.spawner.names == []


async def test_a_spool_without_prints_is_deleted(fixture: Fixture):
    spool = await fixture.service.create_spool(SPOOL)
    await fixture.service.delete_spool(spool["id"])
    assert await fixture.service.list_spools() == []
    assert fixture.cache.invalidated_prefixes == ["history:"]


async def test_a_spool_with_prints_is_not_deleted(fixture: Fixture):
    spool = await fixture.service.create_spool(SPOOL)
    await fixture.repository.link_print_spool("job1", spool["id"], 1.0)
    with pytest.raises(SpoolInUseError):
        await fixture.service.delete_spool(spool["id"])
