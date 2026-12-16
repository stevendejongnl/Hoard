"""The app factory: the routes, the MCP endpoint and the built frontend, from the settings."""

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from app.bootstrap.event_stream import stream
from app.bootstrap.lifespan import create_lifespan
from app.bootstrap.mcp_wiring import create_client_reader, create_mcp_server_provider
from app.bootstrap.services import install_services
from app.bootstrap.settings import Settings
from app.bootstrap.static_site import mount_static_site
from app.control.composition import routers as control_routers
from app.control.composition import temperature_router
from app.db import Database
from app.file_names import EmptyFileNameError
from app.health.composition import router as system_router
from app.mcp.endpoint import create_mcp_router
from app.power.composition import auto_power_off_router, power_sequence_router, switch_router
from app.printing.composition import chunk_router, file_router, history_router, print_router
from app.projects.composition import router as project_router
from app.routes import (
    detection,
    energy,
    predict,
    push,
    search,
    webcams,
)
from app.routes.dependencies import AppSettings
from app.spools.composition import router as spool_router
from app.validation_errors import refuse_empty_file_name, refuse_invalid_request

APP_VERSION = os.getenv("APP_VERSION", "dev")


ROUTERS = (
    switch_router,
    *control_routers,
    auto_power_off_router,
    power_sequence_router,
    energy.router,
    chunk_router,
    file_router,
    webcams.router,
    history_router,
    predict.router,
    spool_router,
    search.router,
    project_router,
    print_router,
    push.router,
    temperature_router,
    system_router,
    detection.router,
)


async def version(app_settings: AppSettings):
    return {"version": APP_VERSION, "upload_chunk_megabytes": app_settings.upload_chunk_megabytes}


def create_app(app_settings: Any = None) -> FastAPI:
    """The Hoard app: its routes, the MCP endpoint and the built frontend, from the settings it is given.

    Without settings it reads them once, from the environment, and keeps them on the state of the app."""
    app_settings = app_settings or Settings()
    app = FastAPI(title="Hoard", lifespan=create_lifespan(app_settings))
    install_services(app, Database(app_settings.database_path), app_settings)
    app.add_exception_handler(RequestValidationError, refuse_invalid_request)
    app.add_exception_handler(EmptyFileNameError, refuse_empty_file_name)
    for router in ROUTERS:
        app.include_router(router)
    app.include_router(
        create_mcp_router(create_mcp_server_provider(app, APP_VERSION), create_client_reader(app_settings))
    )
    app.add_api_route("/api/version", version, methods=["GET"])
    app.add_api_route("/stream", stream, methods=["GET"])
    mount_static_site(app, Path(app_settings.static_dir))
    return app
