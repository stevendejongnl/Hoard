import asyncio
import logging

from httpx import AsyncClient

from app.background_tasks import run_in_background
from app.spools.interface.dependencies import provide_spool_price_recalculator
from tests.route_fakes import override_provider


async def test_a_running_task_is_kept_until_it_is_done():
    kept: set[asyncio.Task] = set()
    release = asyncio.Event()

    async def work() -> None:
        await release.wait()

    task = run_in_background("waiting", work(), kept)
    await asyncio.sleep(0)
    assert kept == {task}
    release.set()
    await task
    await asyncio.sleep(0)
    assert kept == set()


async def test_a_failing_task_is_logged_with_its_name(caplog):
    async def work() -> None:
        raise RuntimeError("boom")

    with caplog.at_level(logging.ERROR):
        await run_in_background("price recalculation", work(), set())
    assert "price recalculation" in caplog.text
    assert "boom" in caplog.text


async def test_a_failing_price_recalculation_is_logged(client: AsyncClient, provider_overrides, caplog):
    async def recalculate(spool_id: int) -> None:
        raise RuntimeError("influx is down")

    override_provider(provider_overrides, provide_spool_price_recalculator, recalculate)
    spool = (
        await client.post(
            "/api/spools",
            json={
                "brand": "A",
                "material": "PLA",
                "color": "Red",
                "cost_per_gram": 0.03,
                "initial_weight_g": 1000,
                "current_weight_g": 900,
            },
        )
    ).json()
    with caplog.at_level(logging.ERROR):
        await client.patch(f"/api/spools/{spool['id']}", json={"cost_per_gram": 0.06})
        await asyncio.sleep(0.05)
    assert "influx is down" in caplog.text
