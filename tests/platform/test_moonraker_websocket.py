import asyncio
import json
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import httpx
from websockets.exceptions import ConnectionClosed
from websockets.protocol import State

from app.platform.moonraker.client import MoonrakerClient

SETTINGS = SimpleNamespace(moonraker_url="http://printer", moonraker_ws="ws://printer/websocket")
NOTIFICATION = json.dumps({"method": "notify_history_changed", "params": [{"action": "added"}]})


class ScriptedSocket:
    """Yields its frames, then raises its ending or waits until it is closed."""

    def __init__(self, frames: list[Any], ending: Exception | None = None) -> None:
        self.frames = frames
        self.ending = ending
        self.sent: list[str] = []
        self.state = State.OPEN
        self.closed = asyncio.Event()

    async def send(self, message: str) -> None:
        self.sent.append(message)

    async def close(self) -> None:
        self.state = State.CLOSED
        self.closed.set()

    def __aiter__(self) -> AsyncIterator[Any]:
        return self.iterate()

    async def iterate(self) -> AsyncIterator[Any]:
        for frame in self.frames:
            yield frame
        if self.ending:
            raise self.ending
        await self.closed.wait()


class ScriptedConnection:
    def __init__(self, socket: ScriptedSocket, failure: Exception | None) -> None:
        self.socket = socket
        self.failure = failure

    async def __aenter__(self) -> ScriptedSocket:
        if self.failure:
            raise self.failure
        return self.socket

    async def __aexit__(self, *exception_details: Any) -> None:
        return None


class Harness:
    """Connects to the next scripted socket and stops the client at the first reconnect pause after the script."""

    def __init__(self, *sockets: ScriptedSocket | Exception, http_client_factory: Any = None) -> None:
        self.script = list(sockets)
        self.reconnect_pauses = 0
        self.watchdog_pauses = 0
        self.watchdog_advances: list[float] = []
        self.seconds = 1000.0
        self.seed_at_once = http_client_factory is not None
        self.client = MoonrakerClient(
            app_settings=SETTINGS,
            connect=self.connect,
            sleep=self.sleep,
            clock=lambda: self.seconds,
            http_client_factory=http_client_factory,
        )

    def connect(self, address: str, **keywords: Any) -> ScriptedConnection:
        next_item = self.script.pop(0)
        if isinstance(next_item, Exception):
            return ScriptedConnection(ScriptedSocket([]), next_item)
        return ScriptedConnection(next_item, None)

    async def sleep(self, seconds: float) -> None:
        if seconds == 5:
            self.reconnect_pauses += 1
            await self.stop_when_the_script_is_done()
            return
        if seconds == 2 and self.seed_at_once:
            return
        if seconds == 30 and self.watchdog_advances:
            self.watchdog_pauses += 1
            self.seconds += self.watchdog_advances.pop(0)
            return
        await asyncio.Event().wait()

    async def stop_when_the_script_is_done(self) -> None:
        if not self.script:
            await self.client.stop()

    async def run(self) -> None:
        await asyncio.wait_for(self.client.connect_ws(), timeout=5)


class Recorder:
    def __init__(self) -> None:
        self.calls: list[list[Any]] = []

    async def __call__(self, params: list[Any]) -> None:
        self.calls.append(params)


async def test_text_frames_reach_the_handlers_and_binary_frames_are_ignored() -> None:
    socket = ScriptedSocket([NOTIFICATION, b"\x00binary", NOTIFICATION], ending=ConnectionClosed(None, None))
    harness = Harness(socket)
    recorder = Recorder()
    harness.client.on("notify_history_changed", recorder)
    await harness.run()
    assert recorder.calls == [[{"action": "added"}], [{"action": "added"}]]


async def test_every_connection_subscribes_to_the_printer_objects_with_an_increasing_request_id() -> None:
    first = ScriptedSocket([], ending=ConnectionClosed(None, None))
    second = ScriptedSocket([], ending=ConnectionClosed(None, None))
    harness = Harness(first, second)
    await harness.run()
    messages = [json.loads(socket.sent[0]) for socket in (first, second)]
    assert [message["method"] for message in messages] == ["printer.objects.subscribe"] * 2
    assert [message["id"] for message in messages] == [1, 2]


async def test_a_closed_connection_is_reconnected_after_a_pause_and_the_next_frames_are_handled() -> None:
    first = ScriptedSocket([], ending=ConnectionClosed(None, None))
    second = ScriptedSocket([NOTIFICATION], ending=ConnectionClosed(None, None))
    harness = Harness(first, second)
    recorder = Recorder()
    harness.client.on("notify_history_changed", recorder)
    await harness.run()
    assert harness.reconnect_pauses == 2
    assert recorder.calls == [[{"action": "added"}]]


async def test_a_failing_connection_and_a_failing_frame_loop_are_both_retried() -> None:
    broken = ScriptedSocket([], ending=RuntimeError("broken pipe"))
    good = ScriptedSocket([NOTIFICATION], ending=ConnectionClosed(None, None))
    harness = Harness(OSError("refused"), broken, good)
    recorder = Recorder()
    harness.client.on("notify_history_changed", recorder)
    await harness.run()
    assert harness.reconnect_pauses == 3
    assert recorder.calls == [[{"action": "added"}]]


async def test_a_silent_connection_is_closed_by_the_watchdog_after_ninety_seconds_without_a_frame() -> None:
    socket = ScriptedSocket([])
    harness = Harness(socket)
    harness.watchdog_advances = [60.0, 60.0]
    await harness.run()
    assert harness.watchdog_pauses == 2
    assert socket.state is State.CLOSED


async def test_a_connection_that_stays_within_ninety_seconds_is_not_closed_by_the_watchdog() -> None:
    socket = ScriptedSocket([])
    harness = Harness(socket)
    harness.watchdog_advances = [89.0]
    run = asyncio.create_task(harness.run())
    while harness.watchdog_pauses < 1:
        await asyncio.sleep(0)
    assert socket.state is State.OPEN
    await harness.client.stop()
    await run


async def test_stop_closes_the_open_connection_and_ends_the_reconnect_loop() -> None:
    socket = ScriptedSocket([])
    harness = Harness(socket)
    run = asyncio.create_task(harness.run())
    while not socket.sent:
        await asyncio.sleep(0)
    await harness.client.stop()
    await run
    assert socket.state is State.CLOSED
    assert harness.reconnect_pauses == 0


async def test_the_subscription_result_is_handled_as_a_status_update() -> None:
    answer = json.dumps({"result": {"status": {"extruder": {}}}})
    harness = Harness(ScriptedSocket([answer], ending=ConnectionClosed(None, None)))
    recorder = Recorder()
    harness.client.on("notify_status_update", recorder)
    await harness.run()
    assert recorder.calls == [[{"extruder": {}}]]


async def test_a_failing_handler_and_invalid_json_do_not_stop_the_frames_after_them() -> None:
    frames = ["not json", NOTIFICATION, NOTIFICATION]
    harness = Harness(ScriptedSocket(frames, ending=ConnectionClosed(None, None)))
    calls: list[list[Any]] = []

    async def fails_once(params: list[Any]) -> None:
        calls.append(params)
        if len(calls) == 1:
            raise RuntimeError("handler failed")

    recorder = Recorder()
    harness.client.on("notify_history_changed", fails_once)
    harness.client.on("notify_history_changed", recorder)
    await harness.run()
    assert len(calls) == 2
    assert len(recorder.calls) == 2


async def test_the_subscription_asks_for_the_file_position_next_to_the_slicer_progress() -> None:
    socket = ScriptedSocket([], ending=ConnectionClosed(None, None))
    await Harness(socket).run()
    subscribed = json.loads(socket.sent[0])["params"]["objects"]
    assert {"virtual_sdcard", "display_status"} <= set(subscribed)


async def test_the_first_state_is_queried_once_connected_and_handled_as_a_status_update() -> None:
    queries: list[dict[str, Any]] = []

    def answer(request: httpx.Request) -> httpx.Response:
        queries.append(dict(request.url.params))
        return httpx.Response(200, json={"result": {"status": {"print_stats": {"state": "standby"}}}})

    harness = Harness(
        ScriptedSocket([]), http_client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(answer))
    )
    received = asyncio.Event()
    calls: list[list[Any]] = []

    async def handler(params: list[Any]) -> None:
        calls.append(params)
        received.set()

    harness.client.on("notify_status_update", handler)
    run = asyncio.create_task(harness.run())
    await asyncio.wait_for(received.wait(), timeout=5)
    await harness.client.stop()
    await run
    assert calls == [[{"print_stats": {"state": "standby"}}]]
    assert {"virtual_sdcard", "display_status"} <= set(queries[0])
