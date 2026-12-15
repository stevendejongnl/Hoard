import asyncio
import json
import logging
from collections.abc import Awaitable, Callable, Coroutine
from typing import Any, BinaryIO
from urllib.parse import quote

import httpx
import websockets
from websockets.exceptions import ConnectionClosed
from websockets.protocol import State

from app.config import settings
from app.file_names import convert_file_name
from app.moonraker_connection import CONNECT_TIMEOUT_SECONDS, ConnectionBreaker, GuardedTransport

log = logging.getLogger(__name__)

NotifyHandler = Callable[[list[Any]], Coroutine[Any, Any, None]]

DEFAULT_TIMEOUT = httpx.Timeout(5, connect=CONNECT_TIMEOUT_SECONDS)
REQUEST_TIMEOUT = httpx.Timeout(15, connect=CONNECT_TIMEOUT_SECONDS)
TRANSFER_TIMEOUT = httpx.Timeout(300, connect=CONNECT_TIMEOUT_SECONDS)


def build_file_url(moonraker_url: str, root: str, name: str) -> str:
    """The URL of a file under a printer root: the name is converted to stay inside it, every segment is encoded."""
    segments = convert_file_name(name).split("/")
    encoded = "/".join(quote(segment, safe="") for segment in segments)
    return f"{moonraker_url}/server/files/{root}/{encoded}"


def unwrap_result(response: httpx.Response) -> Any:
    """The answer once, without Moonraker's result wrapper when it has one."""
    body = response.json()
    return body.get("result", body) if isinstance(body, dict) else body


class MoonrakerClient:
    def __init__(
        self,
        app_settings: Any = settings,
        http_client_factory: Callable[[], Any] | None = None,
        connect: Callable[..., Any] = websockets.connect,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = lambda: asyncio.get_event_loop().time(),
        breaker: ConnectionBreaker | None = None,
    ) -> None:
        self._settings = app_settings
        self.breaker = breaker or ConnectionBreaker()
        self._http_client_factory = http_client_factory or self.http_client
        self._connect = connect
        self._sleep = sleep
        self._clock = clock
        self._ws: websockets.ClientConnection | None = None
        self._handlers: dict[str, list[NotifyHandler]] = {}
        self._running = False
        self._req_id = 0
        self._last_msg_at: float = 0.0
        self._connection_tasks: set[asyncio.Task[None]] = set()

    def http_client(self, timeout: httpx.Timeout = DEFAULT_TIMEOUT) -> httpx.AsyncClient:
        """A client for the printer's host: it fails at once while the printer is known to be off."""
        return httpx.AsyncClient(transport=GuardedTransport(self.breaker), timeout=timeout)

    @property
    def base_url(self) -> str:
        return self._settings.moonraker_url

    # ── REST ──────────────────────────────────────────────────────────────────

    async def get(self, path: str, **params: Any) -> Any:
        async with self._http_client_factory() as client:
            r = await client.get(
                f"{self._settings.moonraker_url}{path}",
                params=params or None,
                timeout=REQUEST_TIMEOUT,
            )
            r.raise_for_status()
            return unwrap_result(r)

    async def post(self, path: str, **data: Any) -> Any:
        async with self._http_client_factory() as client:
            r = await client.post(
                f"{self._settings.moonraker_url}{path}",
                json=data or None,
                timeout=REQUEST_TIMEOUT,
            )
            r.raise_for_status()
            return unwrap_result(r)

    async def upload_file(self, filename: str, content: bytes | BinaryIO) -> Any:
        """Send a file to the printer; an open file is streamed, not read into memory first."""
        async with self._http_client_factory() as client:
            r = await client.post(
                f"{self._settings.moonraker_url}/server/files/upload",
                files={"file": (filename, content, "application/octet-stream")},
                timeout=TRANSFER_TIMEOUT,
            )
            r.raise_for_status()
            return r.json()

    # ── Convenience REST wrappers ─────────────────────────────────────────────

    async def get_printer_objects(self) -> dict[str, Any]:
        return await self.get(
            "/printer/objects/query",
            print_stats="",
            extruder="",
            heater_bed="",
            toolhead="",
        )

    async def get_files(self) -> list[dict[str, Any]]:
        result = await self.get("/server/files/list", root="gcodes")
        return result if isinstance(result, list) else result.get("files", [])

    async def get_file_metadata(self, filename: str) -> dict[str, Any]:
        return await self.get("/server/files/metadata", filename=filename)

    async def download_file(self, filename: str) -> bytes:
        async with self._http_client_factory() as client:
            r = await client.get(
                build_file_url(self._settings.moonraker_url, "gcodes", filename),
                timeout=TRANSFER_TIMEOUT,
            )
            r.raise_for_status()
            return r.content

    async def download_log(self, name: str) -> bytes:
        """A log file of Klipper or Moonraker, from the `logs` root of the printer host."""
        async with self._http_client_factory() as client:
            r = await client.get(
                build_file_url(self._settings.moonraker_url, "logs", f"{name}.log"),
                timeout=TRANSFER_TIMEOUT,
            )
            r.raise_for_status()
            return r.content

    async def download_file_partial(self, filename: str, size: int = 131072) -> bytes:
        """Fetch only the first `size` bytes via HTTP Range — fast for thumbnail extraction."""
        async with self._http_client_factory() as client:
            r = await client.get(
                build_file_url(self._settings.moonraker_url, "gcodes", filename),
                headers={"Range": f"bytes=0-{size - 1}"},
                timeout=REQUEST_TIMEOUT,
            )
            # 206 Partial Content or 200 OK both acceptable
            if r.status_code not in (200, 206):
                r.raise_for_status()
            return r.content

    async def get_history_job(self, job_id: str) -> dict[str, Any]:
        result = await self.get("/server/history/job", uid=job_id)
        return result.get("job", result)

    async def get_proc_stats(self) -> dict[str, Any]:
        return await self.get("/machine/proc_stats")

    # ── WebSocket ─────────────────────────────────────────────────────────────

    def on(self, method: str, handler: NotifyHandler) -> None:
        self._handlers.setdefault(method, []).append(handler)

    def handlers_for(self, method: str) -> list[NotifyHandler]:
        return self._handlers.get(method, [])

    async def _seed_initial_state(self) -> None:
        await self._sleep(2)
        try:
            result = await self.get(
                "/printer/objects/query",
                print_stats="",
                display_status="",
                virtual_sdcard="",
                motion_report="",
                extruder="",
                heater_bed="",
            )
            status = result.get("status", {})
            if status:
                for handler in self._handlers.get("notify_status_update", []):
                    await handler([status])
        except Exception as exc:
            log.warning("Initial state seed error: %s", exc)

    async def connect_ws(self) -> None:
        self._running = True
        while self._running:
            try:
                async with self._connect(
                    self._settings.moonraker_ws,
                    ping_interval=20,
                    ping_timeout=30,
                ) as ws:
                    self._ws = ws
                    self._last_msg_at = self._clock()
                    log.info("Moonraker WS connected")
                    await self._subscribe(ws)
                    self._start_connection_task(self._seed_initial_state())
                    self._start_connection_task(self._watchdog(ws))
                    async for raw in ws:
                        self._last_msg_at = self._clock()
                        if isinstance(raw, str):
                            await self._dispatch(raw)
            except ConnectionClosed:
                log.warning("Moonraker WS closed, reconnecting in 5s")
            except Exception as exc:
                log.warning("Moonraker WS error: %s, reconnecting in 5s", exc)
            finally:
                self._ws = None
                await self._cancel_connection_tasks()
            if self._running:
                await self._sleep(5)

    def _start_connection_task(self, work: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(work)
        self._connection_tasks.add(task)
        task.add_done_callback(self._connection_tasks.discard)

    async def _cancel_connection_tasks(self) -> None:
        tasks = list(self._connection_tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _watchdog(self, ws: websockets.ClientConnection) -> None:
        """Force-close the WS if no message arrives for 90s — catches silent subscription loss after Klipper restarts."""
        while ws.state is State.OPEN:
            await self._sleep(30)
            idle = self._clock() - self._last_msg_at
            if idle > 90:
                log.warning("Moonraker WS silent for %.0fs — forcing reconnect", idle)
                await ws.close()
                return

    async def stop(self) -> None:
        self._running = False
        if self._ws:
            await self._ws.close()

    async def _subscribe(self, ws: websockets.ClientConnection) -> None:
        self._req_id += 1
        await ws.send(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "printer.objects.subscribe",
                    "params": {
                        "objects": {
                            "print_stats": None,
                            "display_status": None,
                            "virtual_sdcard": None,
                            "motion_report": None,
                            "extruder": None,
                            "heater_bed": None,
                            "toolhead": None,
                        }
                    },
                    "id": self._req_id,
                }
            )
        )

    async def _dispatch(self, raw: str) -> None:
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            return

        # Subscription result carries the initial full status — process it like a notification
        if "result" in msg and isinstance(msg.get("result"), dict):
            status = msg["result"].get("status")
            if status and isinstance(status, dict):
                for handler in self._handlers.get("notify_status_update", []):
                    try:
                        await handler([status])
                    except Exception as exc:
                        log.error("Handler initial_state error: %s", exc)
            return

        method = msg.get("method")
        if method and method in self._handlers:
            params = msg.get("params", [])
            for handler in self._handlers[method]:
                try:
                    await handler(params)
                except Exception as exc:
                    log.error("Handler %s error: %s", method, exc)


moonraker = MoonrakerClient()
