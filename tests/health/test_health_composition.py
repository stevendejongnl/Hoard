"""The composition of the health context: what the routes and the background loops are given."""

import asyncio

from fastapi import FastAPI, Request

from app.bootstrap.services import install_services
from app.db import Database
from app.health.composition import (
    build_fault_watcher,
    build_pi_stats_poller,
    build_system_overview,
)
from app.health.interface.dependencies import (
    provide_hidden_rows_repository,
    provide_system_fault_repository,
    provide_system_overview_factory,
)
from tests.health.health_fakes import OnePassSleep, RecordingPublisher
from tests.route_fakes import FakeMoonraker
from tests.settings_fakes import isolated_settings


class RecordingFaults:
    def __init__(self) -> None:
        self.stored: list[list[str]] = []

    async def record_system_faults(self, faults, now: int) -> None:
        self.stored.append([fault["key"] for fault in faults])

    async def prune_system_faults(self, keep: int = 500) -> None:
        return None


class FakeStatsMoonraker(FakeMoonraker):
    async def get_proc_stats(self) -> dict:
        return {"cpu_temp": 41.0}


async def run_until_stopped(loop) -> None:
    try:
        await loop
    except asyncio.CancelledError:
        pass


def test_the_providers_hand_out_what_the_composition_root_installed():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    request = Request({"type": "http", "app": application})
    assert provide_system_fault_repository(request) is application.state.system_fault_repository
    assert provide_hidden_rows_repository(request) is application.state.hidden_rows_repository
    assert provide_system_overview_factory(request) is build_system_overview


async def test_the_fault_watcher_reads_the_host_through_the_moonraker_it_is_given():
    moonraker, faults, publisher = FakeMoonraker(), RecordingFaults(), RecordingPublisher()
    extra = {"key": "detector.stale", "severity": "warning", "source": "Detector", "title": "Stale", "detail": ""}
    watcher = build_fault_watcher(
        faults, moonraker, lambda: False, publisher, read_extra_faults=lambda: [extra], sleep=OnePassSleep(0)
    )
    await run_until_stopped(watcher)
    assert "/machine/proc_stats" in [path for path, _params in moonraker.asked]
    assert "detector.stale" in faults.stored[0]
    assert publisher.broadcasts == [("system_faults", {"active_count": len(faults.stored[0])})]


async def test_the_pi_stats_poller_publishes_what_the_moonraker_it_is_given_reports():
    publisher = RecordingPublisher()
    await run_until_stopped(build_pi_stats_poller(FakeStatsMoonraker(), publisher, sleep=OnePassSleep(0)))
    assert [(event, data["cpu_temp"]) for event, data in publisher.broadcasts] == [("pi_stats", 41.0)]
