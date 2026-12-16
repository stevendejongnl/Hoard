import asyncio
from typing import Any

from app.printing.composition import register_ws_handlers


class FakeTracker:
    async def handle_status_update(self, params: list[Any]) -> None:
        return None


class FakeMoonraker:
    def __init__(self) -> None:
        self.handlers: dict[str, Any] = {}
        self.seeded = asyncio.Event()

    def on(self, method: str, handler: Any) -> None:
        self.handlers[method] = handler

    async def _seed_initial_state(self) -> None:
        self.seeded.set()


def test_the_tracker_is_registered_for_the_status_updates_of_the_printer() -> None:
    tracker = FakeTracker()
    moonraker = FakeMoonraker()
    register_ws_handlers(tracker, moonraker)
    assert moonraker.handlers["notify_status_update"] == tracker.handle_status_update


async def test_a_klipper_that_is_ready_again_has_its_state_read_again() -> None:
    moonraker = FakeMoonraker()
    register_ws_handlers(FakeTracker(), moonraker)
    await moonraker.handlers["notify_klippy_ready"]([])
    await asyncio.wait_for(moonraker.seeded.wait(), timeout=1)
