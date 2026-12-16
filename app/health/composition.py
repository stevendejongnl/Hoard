"""The one file of the health context that sees all its layers: it builds the use cases from the real collaborators."""

from typing import Any

from app.health.application.ports import HiddenRowsRepository, HostReadingsSource, SystemFaultHistory
from app.health.application.system_overview import SystemOverview
from app.health.infrastructure.moonraker_host_readings import MoonrakerHostReadings


def build_host_readings(moonraker: Any) -> HostReadingsSource:
    return MoonrakerHostReadings(moonraker)


def build_system_overview(
    moonraker: Any, fault_history: SystemFaultHistory, hidden_rows: HiddenRowsRepository
) -> SystemOverview:
    return SystemOverview(build_host_readings(moonraker), fault_history, hidden_rows)


__all__ = [
    "build_host_readings",
    "build_system_overview",
]
