"""What the system page shows: the host as it is now, its fault history and the rows the user hid."""

from typing import Any

from app.health.application.host_reader import read_host
from app.health.application.ports import HiddenRowsRepository, HostReadingsSource, SystemFaultHistory
from app.health.domain.fault_detectors import detect_faults
from app.health.domain.system_sections import build_sections


class SystemOverview:
    def __init__(
        self, host_readings: HostReadingsSource, fault_history: SystemFaultHistory, hidden_rows: HiddenRowsRepository
    ) -> None:
        self.host_readings = host_readings
        self.fault_history = fault_history
        self.hidden_rows = hidden_rows

    async def read_overview(self) -> dict[str, Any]:
        readings = await read_host(self.host_readings)
        return {
            "reachable": readings["reachable"],
            "sections": build_sections(readings),
            "active_faults": detect_faults(readings),
            "fault_history": await self.fault_history.list_system_faults(),
            "hidden": await self.list_hidden_rows(),
        }

    async def list_hidden_rows(self) -> list[str]:
        return await self.hidden_rows.list_hidden_system_rows()

    async def set_hidden_rows(self, keys: list[str]) -> None:
        await self.hidden_rows.set_hidden_system_rows(keys)
