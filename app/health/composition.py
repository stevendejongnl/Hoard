"""The one file of the health context that sees all its layers: it builds the use cases from the real collaborators."""

from typing import Any

from app.health.application.ports import HiddenRowsRepository, HostReadingsSource, SystemFaultHistory
from app.health.application.system_overview import SystemOverview
from app.health.infrastructure.in_memory_hidden_rows import InMemoryHiddenRowsRepository
from app.health.infrastructure.in_memory_system_faults import InMemorySystemFaultRepository
from app.health.infrastructure.moonraker_host_readings import MoonrakerHostReadings
from app.health.infrastructure.schema import create_health_schema
from app.health.infrastructure.sqlite_hidden_rows import SqliteHiddenRowsRepository
from app.health.infrastructure.sqlite_system_faults import SqliteSystemFaultRepository


def build_host_readings(moonraker: Any) -> HostReadingsSource:
    return MoonrakerHostReadings(moonraker)


def build_system_overview(
    moonraker: Any, fault_history: SystemFaultHistory, hidden_rows: HiddenRowsRepository
) -> SystemOverview:
    return SystemOverview(build_host_readings(moonraker), fault_history, hidden_rows)


__all__ = [
    "InMemoryHiddenRowsRepository",
    "InMemorySystemFaultRepository",
    "SqliteHiddenRowsRepository",
    "SqliteSystemFaultRepository",
    "build_host_readings",
    "build_system_overview",
    "create_health_schema",
]
