"""The spool side of a print: the loaded spool at the start, the charge at the end, the link and the recalculation."""

from typing import Any

from app.spools.contracts import PrintSpools
from app.spools.infrastructure.in_memory_spools import InMemorySpoolRepository
from tests.spools.spool_fakes import FakeSpoolCache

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


class Fixture:
    def __init__(self) -> None:
        self.repository = InMemorySpoolRepository()
        self.cache = FakeSpoolCache()
        self.print_spools = PrintSpools(self.repository, self.cache)


async def test_a_print_that_starts_keeps_the_loaded_spool():
    fixture = Fixture()
    loaded = await fixture.repository.create_spool({**SPOOL, "active": 1})

    await fixture.print_spools.note_print_start("job1")

    assert (await fixture.repository.get_print_spool("job1"))["spool_id"] == loaded["id"]


async def test_a_print_that_starts_without_a_loaded_spool_keeps_none():
    fixture = Fixture()

    await fixture.print_spools.note_print_start("job1")

    assert (await fixture.repository.get_print_spool("job1"))["spool_id"] is None


async def test_charging_a_print_takes_the_filament_off_and_forgets_the_cached_list():
    fixture = Fixture()
    spool = await fixture.repository.create_spool({**SPOOL, "active": 1})
    await fixture.print_spools.note_print_start("job1")

    await fixture.print_spools.charge_print("job1", 30.0)
    await fixture.print_spools.charge_print("job1", 30.0)

    assert (await fixture.repository.get_spool(spool["id"]))["current_weight_g"] == 70.0
    assert fixture.cache.invalidated == ["spools:list"]


async def test_the_spool_of_a_linked_print_is_the_linked_one_and_else_the_loaded_one():
    fixture = Fixture()
    loaded = await fixture.repository.create_spool({**SPOOL, "active": 1})
    other = await fixture.repository.create_spool(SPOOL)
    await fixture.print_spools.link_print("job1", other["id"], 5.0)

    assert (await fixture.print_spools.spool_of("job1"))["id"] == other["id"]
    assert (await fixture.print_spools.spool_of("job2"))["id"] == loaded["id"]


async def test_the_links_and_the_spools_are_given_by_key():
    fixture = Fixture()
    spool = await fixture.repository.create_spool(SPOOL)
    await fixture.print_spools.link_print("job1", spool["id"], 5.0)

    assert list(await fixture.print_spools.links_by_job()) == ["job1"]
    assert list(await fixture.print_spools.spools_by_id()) == [spool["id"]]


async def test_the_prints_of_a_spool_are_recalculated_and_the_successes_counted():
    fixture = Fixture()
    spool = await fixture.repository.create_spool(SPOOL)
    other = await fixture.repository.create_spool(SPOOL)
    for job_id, spool_id in (("a", spool["id"]), ("b", spool["id"]), ("c", other["id"])):
        await fixture.print_spools.link_print(job_id, spool_id, 1.0)
    recalculated: list[str] = []

    async def recalculate_one(job_id: str) -> bool:
        recalculated.append(job_id)
        return job_id == "a"

    done = await fixture.print_spools.recalculate_spool_prints(spool["id"], recalculate_one)

    assert (sorted(recalculated), done) == (["a", "b"], 1)


async def test_a_recalculation_that_fails_is_logged_and_counts_nothing():
    fixture = Fixture()
    spool = await fixture.repository.create_spool(SPOOL)
    await fixture.print_spools.link_print("a", spool["id"], 1.0)

    async def recalculate_one(job_id: str) -> Any:
        raise RuntimeError("influx down")

    assert await fixture.print_spools.recalculate_spool_prints(spool["id"], recalculate_one) == 0
