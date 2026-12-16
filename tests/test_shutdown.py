import asyncio
import logging

import pytest

from app.bootstrap.background import run_logged
from app.bootstrap.lifespan import stop_background_tasks


class FakeShutdown:
    def __init__(self, tasks_finished) -> None:
        self.tasks_finished = tasks_finished
        self.calls: list[tuple[str, bool]] = []

    async def stop_moonraker(self) -> None:
        self.calls.append(("moonraker", self.tasks_finished()))

    def close_influx(self) -> None:
        self.calls.append(("influx", self.tasks_finished()))

    async def close_cache(self) -> None:
        self.calls.append(("cache", self.tasks_finished()))

    async def close_database(self) -> None:
        self.calls.append(("database", self.tasks_finished()))


async def run_until_cancelled(finished: list[str]) -> None:
    try:
        await asyncio.sleep(3600)
    except asyncio.CancelledError:
        await asyncio.sleep(0)
        finished.append("done")
        raise


async def test_the_stores_are_closed_after_the_background_tasks_have_finished():
    finished: list[str] = []
    tasks = [asyncio.create_task(run_until_cancelled(finished))]
    await asyncio.sleep(0)
    shutdown = FakeShutdown(lambda: bool(finished))
    await stop_background_tasks(
        tasks, shutdown.stop_moonraker, shutdown.close_influx, shutdown.close_cache, shutdown.close_database
    )
    assert shutdown.calls == [("moonraker", False), ("influx", True), ("cache", True), ("database", True)]


async def test_a_one_shot_task_that_fails_is_logged(caplog: pytest.LogCaptureFixture):
    async def fails() -> None:
        raise RuntimeError("influx is down")

    with caplog.at_level(logging.ERROR, logger="app.bootstrap.background"):
        await run_logged("startup reconcile", fails())
    assert "startup reconcile" in caplog.text
    assert "influx is down" in caplog.text
