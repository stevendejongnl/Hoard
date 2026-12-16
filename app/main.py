import asyncio
import logging
import mimetypes
import os
import time
from collections.abc import Awaitable, Callable, Coroutine
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app import recorder, server_sent_events, system_faults
from app.chunk_reaper import run_chunk_reaper
from app.config import Settings
from app.db import Database
from app.detection_setup import build_detection_monitor
from app.file_names import EmptyFileNameError
from app.mcp.api_request import InProcessApi
from app.mcp.catalog import build_tool_definitions
from app.mcp.endpoint import create_mcp_router
from app.mcp.server import McpServer
from app.mcp.tokens import McpClient, parse_registered_clients
from app.power.application.auto_power_off import watch_auto_power_off
from app.power.application.printer_power import watch_printer_power
from app.routes import (
    auto_power_off as auto_power_off_routes,
)
from app.routes import (
    chunks,
    control,
    control_layout,
    detection,
    energy,
    files,
    history,
    power_sequence,
    predict,
    printer_commands,
    prints,
    projects,
    push,
    search,
    system,
    temperatures,
    webcams,
)
from app.routes import (
    control_access as control_access_routes,
)
from app.routes.dependencies import AppSettings, EventHub, provide_chunk_directory
from app.routes.projects import enrich_existing_links
from app.services import install_services
from app.spools.composition import router as spool_router
from app.validation_errors import refuse_empty_file_name, refuse_invalid_request

mimetypes.add_type("application/manifest+json", ".webmanifest")

_APP_VERSION = os.getenv("APP_VERSION", "dev")

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)


async def _price_recorder_loop(home_assistant: Any) -> None:
    """Record the current electricity price to InfluxDB every 30 minutes."""
    while True:
        await asyncio.sleep(1800)
        try:
            await home_assistant.record_current_price()
        except Exception as exc:
            log.warning("price recorder error: %s", exc)


def _create_switch_state_reader(event_hub: Any) -> Callable[[], Awaitable[str]]:
    async def read_printer_switch_state() -> str:
        return event_hub.last_value("power").get("switch", "unknown")

    return read_printer_switch_state


def _start_background_tasks(app: FastAPI) -> list[asyncio.Task]:
    """Start the long-running tasks and return the ones that must be cancelled on shutdown."""
    database = app.state.database
    moonraker = app.state.moonraker
    printer_power = app.state.printer_power
    event_hub = app.state.event_hub
    detection_monitor = build_detection_monitor(
        app.state.settings,
        database,
        event_hub,
        app.state.push_notifier.notify,
        moonraker,
        lambda: event_hub.last_value("printer_state"),
    )
    cancellable_tasks = [
        asyncio.create_task(moonraker.connect_ws()),
        asyncio.create_task(server_sent_events._poll_ha(home_assistant=app.state.home_assistant, event_hub=event_hub)),
        asyncio.create_task(server_sent_events._poll_pi_stats(moonraker_client=moonraker, event_hub=event_hub)),
        asyncio.create_task(server_sent_events._poll_printer_state(moonraker_client=moonraker)),
        asyncio.create_task(watch_printer_power(_create_switch_state_reader(event_hub), printer_power)),
        asyncio.create_task(watch_auto_power_off(app.state.auto_power_off)),
        asyncio.create_task(
            system_faults.watch_system_faults(
                database,
                moonraker,
                printer_power.is_expected_off,
                event_hub=event_hub,
                read_extra_faults=detection_monitor.faults if detection_monitor else list,
            )
        ),
    ]
    if detection_monitor:
        cancellable_tasks.append(asyncio.create_task(detection_monitor.run()))
    # Full backfill on startup, then quick reconcile every 5 minutes
    cancellable_tasks.extend(
        [
            asyncio.create_task(_run_logged("startup reconcile", app.state.print_recorder.startup_reconcile())),
            asyncio.create_task(app.state.print_recorder.periodic_reconcile()),
            asyncio.create_task(_run_logged("link enrichment", enrich_existing_links(database, app.state.cache))),
            asyncio.create_task(_price_recorder_loop(app.state.home_assistant)),
            asyncio.create_task(run_chunk_reaper(provide_chunk_directory(), time.time)),
        ]
    )
    return cancellable_tasks


async def _run_logged(name: str, work: Coroutine[Any, Any, Any]) -> None:
    """Run a one-shot task so that its failure is logged and not lost."""
    try:
        await work
    except Exception:
        log.exception("background task %s failed", name)


async def _stop_background_tasks(
    cancellable_tasks: list[asyncio.Task],
    stop_moonraker: Callable[[], Awaitable[None]],
    close_influx: Callable[[], None],
    close_cache: Callable[[], Awaitable[None]],
    close_database: Callable[[], Awaitable[None]],
) -> None:
    await stop_moonraker()
    for task in cancellable_tasks:
        task.cancel()
    await asyncio.gather(*cancellable_tasks, return_exceptions=True)
    close_influx()
    await close_cache()
    await close_database()


def create_lifespan(app_settings: Any):
    """The start and the stop of the app, with the settings it reads. The services come from the state of the app."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await app.state.database.initialise()
        await app.state.cache.connect(app_settings.redis_url)

        server_sent_events.register_ws_handlers(app.state.printer_state_tracker, app.state.moonraker)
        recorder.register_ws_handlers(app.state.print_recorder, app.state.moonraker)
        cancellable_tasks = _start_background_tasks(app)

        log.info("Hoard started, db=%s", app_settings.database_path)
        yield
        await _stop_background_tasks(
            cancellable_tasks,
            app.state.moonraker.stop,
            app.state.influx.close,
            app.state.cache.close,
            app.state.database.close,
        )

    return lifespan


_ROUTERS = (
    control.router,
    auto_power_off_routes.router,
    power_sequence.router,
    energy.router,
    control_access_routes.router,
    control_layout.router,
    printer_commands.router,
    chunks.router,
    files.router,
    webcams.router,
    history.router,
    predict.router,
    spool_router,
    search.router,
    projects.router,
    prints.router,
    push.router,
    temperatures.router,
    system.router,
    detection.router,
)

# Real files of the built frontend (PWA manifest, sw.js, icons) are served as they are, every other path gets
# index.html for client-side routing. These files must not be cached, so a new release reaches the browser.
_BACKEND_PATH_PREFIXES = {"api", "stream", "mcp"}
_NO_CACHE_FILES = {"sw.js", "manifest.webmanifest", "index.html"}


def _create_mcp_server_provider(app: FastAPI) -> Callable[[], McpServer]:
    """The MCP server of `app`, built on the first request, when every route of the app is in place."""
    servers: list[McpServer] = []

    def provide_mcp_server() -> McpServer:
        if not servers:
            servers.append(
                McpServer(
                    build_tool_definitions(app.openapi()),
                    InProcessApi(app),
                    version=_APP_VERSION,
                    control_access=app.state.control_access,
                )
            )
        return servers[0]

    return provide_mcp_server


def _create_client_reader(app_settings: Any) -> Callable[[], dict[str, McpClient]]:
    """Reads the registered MCP clients on every request, so a changed setting counts at once."""

    def read_registered_clients() -> dict[str, McpClient]:
        return parse_registered_clients(app_settings.mcp_clients)

    return read_registered_clients


async def version(app_settings: AppSettings):
    return {"version": _APP_VERSION, "upload_chunk_megabytes": app_settings.upload_chunk_megabytes}


async def _event_stream(request: Request, event_hub: Any, ping_seconds: float = 15.0):
    queue = event_hub.subscribe()
    try:
        while not await request.is_disconnected():
            try:
                yield await asyncio.wait_for(queue.get(), timeout=ping_seconds)
            except TimeoutError:
                yield ": ping\n\n"
    finally:
        event_hub.unsubscribe(queue)


async def stream(request: Request, event_hub: EventHub):
    return StreamingResponse(
        _event_stream(request, event_hub),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _is_backend_path(full_path: str) -> bool:
    first_part = full_path.split("/", 1)[0]
    return first_part in _BACKEND_PATH_PREFIXES


def _mount_static_site(app: FastAPI, static_directory: Path) -> None:
    if not (static_directory / "index.html").is_file():
        return
    app.mount("/assets", StaticFiles(directory=str(static_directory / "assets")), name="assets")

    async def spa(full_path: str):
        if _is_backend_path(full_path):
            raise HTTPException(status_code=404)
        candidate = (static_directory / full_path).resolve()
        if candidate.is_relative_to(static_directory.resolve()) and candidate.is_file():
            headers = {"Cache-Control": "no-cache"} if candidate.name in _NO_CACHE_FILES else None
            return FileResponse(candidate, headers=headers)
        return FileResponse(str(static_directory / "index.html"), headers={"Cache-Control": "no-cache"})

    app.add_api_route("/{full_path:path}", spa, methods=["GET"])


def create_app(app_settings: Any = None) -> FastAPI:
    """The Hoard app: its routes, the MCP endpoint and the built frontend, from the settings it is given.

    Without settings it reads them once, from the environment, and keeps them on the state of the app."""
    app_settings = app_settings or Settings()
    app = FastAPI(title="Hoard", lifespan=create_lifespan(app_settings))
    install_services(app, Database(app_settings.database_path), app_settings)
    app.add_exception_handler(RequestValidationError, refuse_invalid_request)
    app.add_exception_handler(EmptyFileNameError, refuse_empty_file_name)
    for router in _ROUTERS:
        app.include_router(router)
    app.include_router(create_mcp_router(_create_mcp_server_provider(app), _create_client_reader(app_settings)))
    app.add_api_route("/api/version", version, methods=["GET"])
    app.add_api_route("/stream", stream, methods=["GET"])
    _mount_static_site(app, Path(app_settings.static_dir))
    return app


app = create_app()
