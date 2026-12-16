"""Readings of a printer's host, shared by the tests of the health context."""

import asyncio
from typing import Any

HEALTHY: dict[str, Any] = {
    "reachable": True,
    "proc_stats": {"throttled_state": {"bits": 0, "flags": []}},
    "server_info": {"klippy_state": "ready", "warnings": [], "failed_components": []},
    "printer_info": {"state": "ready", "state_message": "Printer is ready"},
    "system_info": {"service_state": {"klipper": {"active_state": "active", "sub_state": "running"}}},
    "objects": {
        "mcu": {"last_stats": {"bytes_invalid": 0}},
        "print_stats": {"state": "standby", "message": ""},
        "tmc2209 stepper_x": {"drv_status": {"cs_actual": 16}},
    },
}


class SilentHost:
    """A source of readings of a host that answers nothing."""

    async def read(self, path: str, **params: str) -> dict[str, Any] | None:
        return None


class ScriptedHost:
    """A source of readings with one scripted answer for each path; a path without one is a failed read."""

    def __init__(self, answers: dict[str, dict[str, Any]]) -> None:
        self.answers = answers
        self.asked: list[tuple[str, dict[str, str]]] = []

    async def read(self, path: str, **params: str) -> dict[str, Any] | None:
        self.asked.append((path, params))
        return self.answers.get(path)


class RecordingPublisher:
    def __init__(self) -> None:
        self.broadcasts: list[tuple[str, dict[str, Any]]] = []

    async def broadcast(self, event: str, data: dict[str, Any]) -> None:
        self.broadcasts.append((event, data))


class OnePassSleep:
    """Lets a poller run one pass, then stops it the way the application shutdown does."""

    def __init__(self, passes: int = 1) -> None:
        self.remaining = passes
        self.seconds: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.seconds.append(seconds)
        self.remaining -= 1
        if self.remaining < 0:
            raise asyncio.CancelledError
