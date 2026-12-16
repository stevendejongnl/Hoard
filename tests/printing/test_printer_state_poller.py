import asyncio
from typing import Any

from app.printing.application.printer_state_poller import poll_printer_state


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


class FakeMoonraker:
    def __init__(self, status: dict[str, Any] | None = None) -> None:
        self.status = status or {}
        self.handled: list[list[Any]] = []
        self.queries: list[tuple[str, dict[str, Any]]] = []
        self.handlers = {"notify_status_update": [self.handle]}

    async def handle(self, params: list[Any]) -> None:
        self.handled.append(params)

    def handlers_for(self, method: str) -> list[Any]:
        return self.handlers.get(method, [])

    async def get(self, path: str, **params: Any) -> Any:
        return {"status": self.status}


async def test_the_printer_state_fallback_hands_the_status_to_the_status_handlers() -> None:
    moonraker = FakeMoonraker(status={"print_stats": {"state": "printing"}})
    sleep = OnePassSleep(1)
    try:
        await poll_printer_state(10, moonraker_client=moonraker, sleep=sleep)
    except asyncio.CancelledError:
        pass
    assert sleep.seconds == [10, 10]
    assert moonraker.handled == [[{"print_stats": {"state": "printing"}}]]


async def failing_handler(params: list[Any]) -> None:
    raise RuntimeError("handler broke")


async def run_printer_state_poll(moonraker: FakeMoonraker) -> None:
    try:
        await poll_printer_state(10, moonraker_client=moonraker, sleep=OnePassSleep(1))
    except asyncio.CancelledError:
        pass


async def test_a_failing_status_handler_does_not_stop_the_other_handlers(caplog) -> None:
    moonraker = FakeMoonraker(status={"print_stats": {"state": "printing"}})
    moonraker.handlers["notify_status_update"].insert(0, failing_handler)
    await run_printer_state_poll(moonraker)
    assert moonraker.handled == [[{"print_stats": {"state": "printing"}}]]
    assert "handler broke" in caplog.text


class DownMoonraker(FakeMoonraker):
    async def get(self, path: str, **params: Any) -> Any:
        raise ConnectionError("moonraker is down")


async def test_a_printer_state_query_that_fails_is_logged(caplog) -> None:
    await run_printer_state_poll(DownMoonraker())
    assert "moonraker is down" in caplog.text
