"""The start and the stop of the app."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI

from app.bootstrap.background import start_background_tasks
from app.printing.composition import register_history_handlers, register_ws_handlers

log = logging.getLogger(__name__)


async def stop_background_tasks(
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

        register_ws_handlers(app.state.printer_state_tracker, app.state.moonraker)
        register_history_handlers(app.state.print_recorder, app.state.moonraker)
        cancellable_tasks = start_background_tasks(app)

        log.info("Hoard started, db=%s", app_settings.database_path)
        yield
        await stop_background_tasks(
            cancellable_tasks,
            app.state.moonraker.stop,
            app.state.influx.close,
            app.state.cache.close,
            app.state.database.close,
        )

    return lifespan
