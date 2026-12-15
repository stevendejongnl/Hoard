"""Hand-written fakes for the collaborators of the routes, and the one place that hands them to the app."""

from datetime import datetime
from typing import Any

import httpx

from app.main import app
from app.routes.dependencies import (
    provide_home_assistant,
    provide_influx,
    provide_moonraker,
    provide_printer_power,
    provide_settings,
)
from tests.settings_fakes import isolated_settings


class FakeMoonraker:
    """Answers get() from a table of path -> result; a result that is an Exception is raised."""

    def __init__(self, answers: dict[str, Any] | None = None) -> None:
        self.answers = answers or {}
        self.asked: list[tuple[str, dict[str, Any]]] = []
        self.posted: list[tuple[str, dict[str, Any]]] = []
        self.uploaded: list[tuple[str, bytes]] = []
        self.metadata: Any = {}
        self.files: Any = []
        self.failure: Exception | None = None
        self.gcode: bytes | None = None
        self.downloads: list[str] = []
        self.logs: dict[str, bytes] = {}

    @property
    def base_url(self) -> str:
        return "http://printer.test"

    def http_client(self, timeout: httpx.Timeout | None = None) -> httpx.AsyncClient:
        """A client for the printer's host that cannot connect: a test that needs answers brings its own client."""

        def refuse(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("The printer does not answer", request=request)

        return httpx.AsyncClient(transport=httpx.MockTransport(refuse))

    async def get(self, path: str, **params: Any) -> Any:
        self.asked.append((path, params))
        answer = self.answers.get(path, {})
        if isinstance(answer, Exception):
            raise answer
        return answer

    async def post(self, path: str, **data: Any) -> Any:
        self.posted.append((path, data))
        if self.failure:
            raise self.failure
        return {}

    async def upload_file(self, filename: str, content: Any) -> Any:
        self.uploaded.append((filename, content.read() if hasattr(content, "read") else content))
        if self.failure:
            raise self.failure
        return {"item": {"path": filename}}

    async def get_files(self) -> Any:
        if self.failure:
            raise self.failure
        return self.files

    async def download_file(self, filename: str) -> bytes:
        self.downloads.append(filename)
        if self.gcode is None:
            raise httpx.ConnectError("no such file")
        return self.gcode

    async def download_file_partial(self, filename: str, size: int = 131072) -> bytes:
        return await self.download_file(filename)

    async def download_log(self, name: str) -> bytes:
        if self.failure:
            raise self.failure
        return self.logs[name]

    async def get_file_metadata(self, filename: str) -> Any:
        if self.failure:
            raise self.failure
        return self.metadata


class FakeInflux:
    def __init__(self, history: list[dict[str, Any]] | None = None) -> None:
        self.history = history or []
        self.by_end_time: dict[tuple[str, float], dict[str, Any]] = {}
        self.deleted: list[tuple[datetime, str]] = []
        self.written: list[dict[str, Any]] = []
        self.limits: list[int] = []
        self.windows: list[tuple[datetime, datetime]] = []

    async def query_history(self, limit: int = 20, offset: int = 0) -> list[dict[str, Any]]:
        self.limits.append(limit)
        return self.history

    async def query_history_between(self, start: datetime, stop: datetime) -> list[dict[str, Any]]:
        self.windows.append((start, stop))
        return self.history

    async def query_by_end_time(self, filename: str, end_time_s: float) -> dict[str, Any] | None:
        return self.by_end_time.get((filename, end_time_s))

    async def delete_print_job(self, timestamp: datetime, filename: str) -> None:
        self.deleted.append((timestamp, filename))

    async def write_print_job(self, **fields: Any) -> None:
        self.written.append(fields)


class FakeHomeAssistant:
    def __init__(
        self,
        energy_kwh: float | None = None,
        average_watts: float = 0.0,
        average_price: float = 0.0,
        states: dict[str, str] | None = None,
    ) -> None:
        self.energy_kwh = energy_kwh
        self.average_watts = average_watts
        self.average_price = average_price
        self.states = states or {}

    async def energy_used_kwh(self, start: datetime, end: datetime) -> float | None:
        return self.energy_kwh

    async def avg_power_over(self, start: datetime, end: datetime) -> float:
        return self.average_watts

    async def avg_price_over(self, start: datetime, end: datetime) -> float:
        return self.average_price

    async def avg_price_hours(self, hours: int = 27) -> float:
        return self.average_price

    async def get_state(self, entity_id: str) -> dict[str, Any]:
        if entity_id not in self.states:
            raise httpx.ConnectError("unreachable")
        return {"state": self.states[entity_id]}


class FakePrinterPower:
    """Records what the routes tell the printer's power."""

    def __init__(self, ready: bool = True) -> None:
        self.ready = ready
        self.calls: list[str] = []

    def note_power_cut(self) -> None:
        self.calls.append("note_power_cut")

    def note_expected_restart(self) -> None:
        self.calls.append("note_expected_restart")

    async def wait_until_ready(self) -> bool:
        self.calls.append("wait_until_ready")
        return self.ready


PROVIDERS = {
    "moonraker": provide_moonraker,
    "influx": provide_influx,
    "home_assistant": provide_home_assistant,
    "printer_power": provide_printer_power,
}


def provide(fake):
    return lambda: fake


class ProviderOverrides:
    """The overrides a test puts on the app, taken away again when the test ends."""

    def __init__(self) -> None:
        self.previous: list[tuple[dict, Any, Any]] = []

    def setitem(self, mapping: dict, key: Any, value: Any) -> None:
        self.previous.append((mapping, key, mapping.get(key, MISSING)))
        mapping[key] = value

    def undo(self) -> None:
        for mapping, key, before in reversed(self.previous):
            restore_item(mapping, key, before)
        self.previous.clear()


MISSING = object()


def restore_item(mapping: dict, key: Any, before: Any) -> None:
    if before is MISSING:
        mapping.pop(key, None)
        return
    mapping[key] = before


def override_provider(overrides, provider, value) -> None:
    overrides.setitem(app.dependency_overrides, provider, provide(value))


def install_fakes(overrides, **fakes) -> None:
    """Hand the fakes to the app in place of the real collaborators."""
    for name, fake in fakes.items():
        if fake is not None:
            override_provider(overrides, PROVIDERS[name], fake)


def install_settings(overrides, **values: Any):
    """Hand the routes settings that hold only the given values, and return them."""
    app_settings = isolated_settings(**values)
    override_provider(overrides, provide_settings, app_settings)
    return app_settings


def recording_client_factory(requests: list[httpx.Request], state: str = "on"):
    """A factory of HTTP clients that record every request and answer 200 with a Home Assistant state."""

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"state": state})

    return lambda **options: httpx.AsyncClient(transport=httpx.MockTransport(respond), **options)


def refusing_client_factory():
    """A factory of HTTP clients that cannot connect to anything, as when Home Assistant is down."""

    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Home Assistant does not answer", request=request)

    return lambda **options: httpx.AsyncClient(transport=httpx.MockTransport(refuse), **options)


def printer_files_client_factory(files: dict[str, tuple[bytes, str]]):
    """A factory of HTTP clients that serve the given files of the printer: url path -> (content, content type)."""

    def respond(request: httpx.Request) -> httpx.Response:
        found = files.get(request.url.path)
        if found is None:
            return httpx.Response(404)
        return httpx.Response(200, content=found[0], headers={"content-type": found[1]})

    return lambda **options: httpx.AsyncClient(transport=httpx.MockTransport(respond), **options)
