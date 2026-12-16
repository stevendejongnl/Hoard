import asyncio
from typing import Any

from app.power.contracts import poll_power, read_switch_state_from_hub


class StopAfterPasses:
    """Lets the poller run some passes, then stops it the way the application shutdown does."""

    def __init__(self, passes: int) -> None:
        self.remaining = passes

    async def __call__(self, seconds: float) -> None:
        self.remaining -= 1
        if self.remaining < 0:
            raise asyncio.CancelledError


class RecordingHub:
    def __init__(self, last_power: dict[str, Any] | None = None) -> None:
        self.broadcasts: list[tuple[str, dict[str, Any]]] = []
        self.last_power = last_power or {}

    async def broadcast(self, event: str, data: dict[str, Any]) -> None:
        self.broadcasts.append((event, data))

    def last_value(self, event: str) -> dict[str, Any]:
        return self.last_power if event == "power" else {}


class FakeHomeAssistant:
    def __init__(self, failing: bool = False) -> None:
        self.failing = failing

    async def get_current_power(self) -> float:
        if self.failing:
            raise RuntimeError("down")
        return 118.0

    async def get_current_price(self) -> float:
        return 0.27

    async def get_printer_switch_state(self) -> str:
        return "off"


async def run_power_poll(home_assistant: Any, read_switch_state: Any = None) -> list[tuple[str, dict[str, Any]]]:
    hub = RecordingHub()
    try:
        await poll_power(
            30,
            home_assistant=home_assistant,
            event_hub=hub,
            read_switch_state=read_switch_state,
            sleep=StopAfterPasses(0),
        )
    except asyncio.CancelledError:
        pass
    return hub.broadcasts


async def test_the_power_event_carries_watts_price_and_switch() -> None:
    async def read_switch_state() -> str:
        return "on"

    result = await run_power_poll(FakeHomeAssistant(), read_switch_state)
    assert result == [("power", {"watts": 118.0, "eur_per_kwh": 0.27, "switch": "on"})]


async def test_an_unreadable_switch_is_reported_as_unknown() -> None:
    async def read_switch_state() -> str:
        raise RuntimeError("down")

    ((_, payload),) = await run_power_poll(FakeHomeAssistant(), read_switch_state)
    assert payload["switch"] == "unknown"


async def test_without_a_reader_the_switch_comes_from_home_assistant() -> None:
    ((_, payload),) = await run_power_poll(FakeHomeAssistant())
    assert payload["switch"] == "off"


async def test_a_failing_reading_broadcasts_nothing_and_the_poller_goes_on() -> None:
    assert await run_power_poll(FakeHomeAssistant(failing=True)) == []


async def test_the_hub_reader_gives_the_last_broadcast_switch_state() -> None:
    reader = read_switch_state_from_hub(RecordingHub({"switch": "on"}))
    assert await reader() == "on"


async def test_the_hub_reader_gives_unknown_before_any_broadcast() -> None:
    reader = read_switch_state_from_hub(RecordingHub())
    assert await reader() == "unknown"
