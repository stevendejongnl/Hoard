import asyncio
from typing import Any

from app.power.application.power_sequence import PowerSequence
from app.power.domain.switches import SwitchDefinition, read_switch_definitions

SETTING = """[
 {"label": "Strip", "entity": "switch.strip"},
 {"label": "Pi", "entity": "switch.pi", "requires": "Strip", "ready": "moonraker", "shutdown": "host", "timeout": 60},
 {"label": "Printer", "printer": true, "requires": "Pi", "ready": "klipper"},
 {"label": "Dryer", "entity": "switch.dryer", "requires": "Strip"}
]"""


def definitions() -> list[SwitchDefinition]:
    return read_switch_definitions(SETTING, "switch.printer")


class FakeHouse:
    """The switches, the Pi behind one of them and the Klipper behind another, with one log of what was done."""

    def __init__(self, on: tuple[str, ...] = ()) -> None:
        self.on = set(on)
        self.done: list[str] = []
        self.now = 0.0
        self.boot_seconds = 4.0
        self.time_passes = True
        self.booted_at = 0.0 if "pi" in self.on else None
        self.halted = False
        self.klipper_ready = True
        self.shutdown_failure: Exception | None = None
        self.halt_works = True
        self.print_state = "standby"
        self.unreadable: set[str] = set()
        self.turn_off_failure: Exception | None = None

    def clock(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        if self.time_passes:
            self.now += seconds
        await asyncio.sleep(0)

    async def state(self, definition: SwitchDefinition) -> str:
        if definition.key in self.unreadable:
            return "unknown"
        return "on" if definition.key in self.on else "off"

    async def turn_on(self, definition: SwitchDefinition) -> None:
        self.done.append(f"on {definition.key}")
        self.on.add(definition.key)
        if definition.key == "pi":
            self.booted_at, self.halted = self.now + self.boot_seconds, False

    async def turn_off(self, definition: SwitchDefinition) -> None:
        if self.turn_off_failure:
            raise self.turn_off_failure
        self.done.append(f"off {definition.key}")
        self.on.discard(definition.key)
        if definition.key == "pi":
            self.booted_at = None

    def moonraker_answers(self) -> bool:
        return not self.halted and self.booted_at is not None and self.now >= self.booted_at

    async def get(self, path: str, **params: Any) -> Any:
        if not self.moonraker_answers():
            raise ConnectionError("no answer")
        klipper_up = self.klipper_ready and "printer" in self.on
        return {"klippy_state": "ready" if klipper_up else "disconnected"}

    async def post(self, path: str, **data: Any) -> Any:
        if self.shutdown_failure:
            raise self.shutdown_failure
        self.done.append(path)
        self.halted = self.halt_works
        return {}

    def note_power_cut(self) -> None:
        self.done.append("power cut expected")

    async def wait_until_ready(self) -> bool:
        await self.sleep(2)
        return self.klipper_ready and "printer" in self.on


def create_sequence(house: FakeHouse) -> PowerSequence:
    return PowerSequence(
        definitions,
        switches=house,
        klipper=house,
        printer_power=house,
        read_print_state=lambda: house.print_state,
        sleep=house.sleep,
        clock=house.clock,
    )
