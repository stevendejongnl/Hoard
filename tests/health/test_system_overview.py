from typing import Any

from app.health.application.system_overview import SystemOverview
from tests.health.health_fakes import ScriptedHost, SilentHost


class InMemoryFaultHistory:
    def __init__(self, faults: list[dict[str, Any]]) -> None:
        self.faults = faults

    async def list_system_faults(self) -> list[dict[str, Any]]:
        return self.faults


class InMemoryHiddenRows:
    def __init__(self) -> None:
        self.keys: list[str] = []

    async def list_hidden_system_rows(self) -> list[str]:
        return list(self.keys)

    async def set_hidden_system_rows(self, keys: list[str]) -> None:
        self.keys = list(keys)


async def test_the_overview_of_a_silent_host_holds_the_fault_the_history_and_the_hidden_rows():
    hidden_rows = InMemoryHiddenRows()
    hidden_rows.keys = ["fans"]
    overview = await SystemOverview(SilentHost(), InMemoryFaultHistory([{"key": "old"}]), hidden_rows).read_overview()
    assert list(overview) == ["reachable", "sections", "active_faults", "fault_history", "hidden"]
    assert overview["reachable"] is False
    assert overview["sections"] == []
    assert [fault["key"] for fault in overview["active_faults"]] == ["host.unreachable"]
    assert overview["fault_history"] == [{"key": "old"}]
    assert overview["hidden"] == ["fans"]


async def test_the_overview_of_an_answering_host_holds_its_sections():
    host = ScriptedHost({"/machine/system_info": {"system_info": {"cpu_info": {"model": "Raspberry Pi 3"}}}})
    overview = await SystemOverview(host, InMemoryFaultHistory([]), InMemoryHiddenRows()).read_overview()
    assert overview["reachable"] is True
    assert "host" in [section["key"] for section in overview["sections"]]


async def test_hidden_rows_that_are_set_replace_the_earlier_ones():
    service = SystemOverview(SilentHost(), InMemoryFaultHistory([]), InMemoryHiddenRows())
    await service.set_hidden_rows(["host.uptime", "fans"])
    await service.set_hidden_rows(["motion"])
    assert await service.list_hidden_rows() == ["motion"]
