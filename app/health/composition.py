"""The one file of the health context that sees all its layers: it builds the use cases and the background
loops from the real collaborators.

The database runs the schema step of the health context. The composition root builds the repositories, the app includes
the system router and starts the fault watcher and the Pi stats poller.
"""

import asyncio
from collections.abc import Callable, Coroutine
from typing import Any

from app.health.application.fault_watcher import watch_system_faults
from app.health.application.pi_stats_poller import poll_pi_stats
from app.health.application.ports import (
    ExpectedOffReader,
    HiddenRowsRepository,
    HostReadingsSource,
    ProcessStatsSource,
    SystemFaultHistory,
    SystemFaultRecorder,
)
from app.health.application.system_overview import SystemOverview
from app.health.domain.system_fault import Fault
from app.health.infrastructure.in_memory_hidden_rows import InMemoryHiddenRowsRepository
from app.health.infrastructure.in_memory_system_faults import InMemorySystemFaultRepository
from app.health.infrastructure.moonraker_host_readings import MoonrakerHostReadings
from app.health.infrastructure.schema import create_health_schema
from app.health.infrastructure.sqlite_hidden_rows import SqliteHiddenRowsRepository
from app.health.infrastructure.sqlite_system_faults import SqliteSystemFaultRepository
from app.health.interface.system_routes import router
from app.shared.application.ports import EventPublisher, Sleep


def build_host_readings(moonraker: Any) -> HostReadingsSource:
    return MoonrakerHostReadings(moonraker)


def build_system_overview(
    moonraker: Any, fault_history: SystemFaultHistory, hidden_rows: HiddenRowsRepository
) -> SystemOverview:
    return SystemOverview(build_host_readings(moonraker), fault_history, hidden_rows)


def build_fault_watcher(
    fault_recorder: SystemFaultRecorder,
    moonraker: Any,
    is_expected_off: ExpectedOffReader,
    event_publisher: EventPublisher,
    read_extra_faults: Callable[[], list[Fault]] = list,
    sleep: Sleep = asyncio.sleep,
) -> Coroutine[Any, Any, None]:
    return watch_system_faults(
        fault_recorder,
        build_host_readings(moonraker),
        is_expected_off,
        event_publisher=event_publisher,
        sleep=sleep,
        read_extra_faults=read_extra_faults,
    )


def build_pi_stats_poller(
    stats_source: ProcessStatsSource, event_publisher: EventPublisher, sleep: Sleep = asyncio.sleep
) -> Coroutine[Any, Any, None]:
    return poll_pi_stats(stats_source=stats_source, event_publisher=event_publisher, sleep=sleep)


__all__ = [
    "InMemoryHiddenRowsRepository",
    "InMemorySystemFaultRepository",
    "SqliteHiddenRowsRepository",
    "SqliteSystemFaultRepository",
    "build_fault_watcher",
    "build_host_readings",
    "build_pi_stats_poller",
    "build_system_overview",
    "create_health_schema",
    "router",
]
