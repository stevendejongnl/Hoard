import asyncio
from types import SimpleNamespace
from typing import Any

from websockets.protocol import State

from app.platform.moonraker.client import MoonrakerClient

SETTINGS = SimpleNamespace(moonraker_url="http://printer", moonraker_ws="ws://printer/websocket")


class FakeWebSocket:
    def __init__(self) -> None:
        self.state = State.OPEN
        self.closed = False
        self.sent: list[str] = []

    async def send(self, message: str) -> None:
        self.sent.append(message)

    async def close(self) -> None:
        self.closed = True
        self.state = State.CLOSED

    def __aiter__(self) -> "FakeWebSocket":
        return self

    async def __anext__(self) -> str:
        await asyncio.sleep(0.01)
        raise StopAsyncIteration


class FakeConnection:
    def __init__(self, websocket: FakeWebSocket) -> None:
        self.websocket = websocket

    def __call__(self, address: str, **options: Any) -> "FakeConnection":
        return self

    async def __aenter__(self) -> FakeWebSocket:
        return self.websocket

    async def __aexit__(self, *exception_details: Any) -> None:
        return None


class PausingSleep:
    """The short pause before a reconnect ends the loop. Every longer sleep waits until it is cancelled."""

    def __init__(self, client_holder: list[MoonrakerClient]) -> None:
        self.client_holder = client_holder
        self.cancelled_sleeps = 0

    async def __call__(self, seconds: float) -> None:
        if seconds == 5:
            self.client_holder[0]._running = False
            return
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled_sleeps += 1
            raise


async def test_the_tasks_of_a_closed_connection_are_cancelled() -> None:
    holder: list[MoonrakerClient] = []
    sleep = PausingSleep(holder)
    client = MoonrakerClient(app_settings=SETTINGS, connect=FakeConnection(FakeWebSocket()), sleep=sleep)
    holder.append(client)
    await client.connect_ws()
    assert sleep.cancelled_sleeps == 2


async def test_stop_closes_the_socket_when_it_is_awaited() -> None:
    websocket = FakeWebSocket()
    client = MoonrakerClient(app_settings=SETTINGS)
    client._ws = websocket
    await client.stop()
    assert websocket.closed
