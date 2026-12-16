"""One contract for every spool repository: the in-memory one and the SQLite one must answer the same way."""

import pytest
import pytest_asyncio

from app.spools.contracts import DuplicateSpoolTagError, SpoolRepository
from app.spools.infrastructure.in_memory_spools import InMemorySpoolRepository
from app.spools.infrastructure.sqlite_spools import SqliteSpoolRepository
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


@pytest_asyncio.fixture(params=["in_memory", "sqlite"])
async def repository(request, tmp_path) -> SpoolRepository:
    if request.param == "in_memory":
        return InMemorySpoolRepository()
    database = await create_initialised_database(str(tmp_path / "contract.db"))
    return SqliteSpoolRepository(database)


async def weight_of(repository: SpoolRepository, spool_id: int) -> float:
    spools = await repository.list_spools()
    return next(spool["current_weight_g"] for spool in spools if spool["id"] == spool_id)


async def test_a_created_spool_is_returned_with_an_id_and_the_defaults(repository):
    spool = await repository.create_spool(SPOOL)

    assert spool["id"] > 0
    assert (spool["brand"], spool["active"], spool["tag_id"]) == ("eSUN", 0, None)
    assert await repository.list_spools() == [spool]


async def test_one_spool_is_found_by_its_id(repository):
    first = await repository.create_spool(SPOOL)
    await repository.create_spool({**SPOOL, "brand": "Prusament"})

    found = await repository.get_spool(first["id"])

    assert found is not None and found["brand"] == "eSUN"


async def test_a_spool_that_does_not_exist_is_not_found(repository):
    assert await repository.get_spool(404) is None


async def test_the_loaded_spool_is_the_only_active_one_and_is_listed_first(repository):
    first = await repository.create_spool({**SPOOL, "active": 1})
    second = await repository.create_spool({**SPOOL, "active": 1})

    assert (await repository.get_active_spool())["id"] == second["id"]
    assert [spool["id"] for spool in await repository.list_spools()][0] == second["id"]
    assert (await repository.get_spool(first["id"]))["active"] == 0


async def test_loading_a_spool_by_update_unloads_the_others(repository):
    first = await repository.create_spool({**SPOOL, "active": 1})
    second = await repository.create_spool(SPOOL)

    await repository.update_spool(second["id"], {"active": 1})

    assert (await repository.get_active_spool())["id"] == second["id"]
    assert (await repository.get_spool(first["id"]))["active"] == 0


async def test_an_update_without_changes_returns_the_spool_and_an_unknown_spool_gives_none(repository):
    spool = await repository.create_spool(SPOOL)

    assert await repository.update_spool(spool["id"], {}) == spool
    assert await repository.update_spool(404, {"notes": "x"}) is None


async def test_an_update_changes_only_the_given_fields(repository):
    spool = await repository.create_spool(SPOOL)

    updated = await repository.update_spool(spool["id"], {"notes": "dry"})

    assert (updated["notes"], updated["brand"]) == ("dry", "eSUN")


async def test_spools_are_searched_by_brand_material_or_color_ignoring_case(repository):
    await repository.create_spool(SPOOL)
    await repository.create_spool({**SPOOL, "brand": "Prusament", "color": "Orange"})

    assert [spool["brand"] for spool in await repository.search_spools("ORANGE", 10)] == ["Prusament"]
    assert [spool["brand"] for spool in await repository.search_spools("pla", 1)] in (["eSUN"], ["Prusament"])
    assert await repository.search_spools("blue", 10) == []


async def test_a_search_treats_a_percent_sign_as_text(repository):
    await repository.create_spool(SPOOL)

    assert await repository.search_spools("%", 10) == []


async def test_a_second_spool_with_the_same_tag_is_refused(repository):
    await repository.create_spool({**SPOOL, "tag_id": "tag-1"})

    with pytest.raises(DuplicateSpoolTagError):
        await repository.create_spool({**SPOOL, "tag_id": "tag-1"})


async def test_a_spool_cannot_take_the_tag_of_another_spool(repository):
    await repository.create_spool({**SPOOL, "tag_id": "tag-1"})
    other = await repository.create_spool({**SPOOL, "tag_id": "tag-2"})

    with pytest.raises(DuplicateSpoolTagError):
        await repository.update_spool(other["id"], {"tag_id": "tag-1"})


async def test_a_spool_is_found_by_its_tag(repository):
    spool = await repository.create_spool({**SPOOL, "tag_id": "tag-1"})

    assert (await repository.find_spool_by_tag("tag-1"))["id"] == spool["id"]
    assert await repository.find_spool_by_tag("unknown") is None


async def test_a_print_is_charged_once_even_when_asked_twice(repository):
    spool = await repository.create_spool(SPOOL)
    await repository.note_print_start("job1", spool["id"])

    assert await repository.charge_print("job1", 30.0) is True
    assert await repository.charge_print("job1", 30.0) is False
    assert await weight_of(repository, spool["id"]) == 70.0


async def test_a_print_that_was_never_started_is_not_charged(repository):
    spool = await repository.create_spool(SPOOL)

    assert await repository.charge_print("unknown", 30.0) is False
    assert await weight_of(repository, spool["id"]) == 100.0


async def test_a_charge_never_takes_a_spool_below_zero(repository):
    spool = await repository.create_spool({**SPOOL, "current_weight_g": 5})
    await repository.note_print_start("job1", spool["id"])

    await repository.charge_print("job1", 20.0)

    assert await weight_of(repository, spool["id"]) == 0
    assert (await repository.get_print_spool("job1"))["charged_g"] == 5


async def test_a_print_that_has_a_spool_already_keeps_it_when_started_again(repository):
    first = await repository.create_spool(SPOOL)
    second = await repository.create_spool(SPOOL)
    await repository.note_print_start("job1", first["id"])
    await repository.note_print_start("job1", second["id"])

    assert (await repository.get_print_spool("job1"))["spool_id"] == first["id"]


async def test_the_prints_that_wait_for_their_charge_are_listed_until_they_are_charged(repository):
    spool = await repository.create_spool(SPOOL)
    await repository.note_print_start("job1", spool["id"])
    await repository.note_print_start("job2", spool["id"])
    await repository.charge_print("job1", 1.0)

    assert await repository.list_jobs_awaiting_charge() == {"job2"}


async def test_linking_a_charged_print_to_another_spool_moves_the_filament_along(repository):
    first = await repository.create_spool(SPOOL)
    second = await repository.create_spool(SPOOL)
    await repository.note_print_start("job1", first["id"])
    await repository.charge_print("job1", 30.0)

    await repository.link_print_spool("job1", second["id"], 30.0)

    assert await weight_of(repository, first["id"]) == 100.0
    assert await weight_of(repository, second["id"]) == 70.0
    assert (await repository.get_print_spool("job1"))["spool_id"] == second["id"]


async def test_linking_a_charged_print_to_the_same_spool_changes_no_weight(repository):
    spool = await repository.create_spool(SPOOL)
    await repository.note_print_start("job1", spool["id"])
    await repository.charge_print("job1", 30.0)

    await repository.link_print_spool("job1", spool["id"], 30.0)

    assert await weight_of(repository, spool["id"]) == 70.0


async def test_linking_a_print_that_was_not_charged_leaves_the_weights_alone(repository):
    first = await repository.create_spool(SPOOL)
    second = await repository.create_spool(SPOOL)

    await repository.link_print_spool("job1", first["id"], 12.5)
    await repository.link_print_spool("job1", second["id"], 12.5)

    assert await weight_of(repository, first["id"]) == 100.0
    assert await weight_of(repository, second["id"]) == 100.0


async def test_the_links_between_prints_and_spools_are_listed(repository):
    spool = await repository.create_spool(SPOOL)
    await repository.link_print_spool("job-1", spool["id"], 12.5)

    assert await repository.list_print_spools() == [
        {"job_id": "job-1", "spool_id": spool["id"], "filament_used_g": 12.5}
    ]


async def test_the_link_of_a_print_carries_the_price_of_its_spool(repository):
    spool = await repository.create_spool(SPOOL)
    await repository.link_print_spool("job-1", spool["id"], 12.5)

    link = await repository.get_print_spool("job-1")

    assert (link["brand"], link["cost_per_gram"], link["filament_used_g"]) == ("eSUN", 0.012, 12.5)
    assert await repository.get_print_spool("unknown") is None


async def test_a_spool_with_a_print_cannot_be_deleted_and_one_without_can(repository):
    used = await repository.create_spool(SPOOL)
    unused = await repository.create_spool(SPOOL)
    await repository.link_print_spool("job1", used["id"], 1.0)

    assert await repository.delete_spool(used["id"]) is False
    assert await repository.delete_spool(unused["id"]) is True
    assert [spool["id"] for spool in await repository.list_spools()] == [used["id"]]
