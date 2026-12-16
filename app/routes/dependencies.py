"""The collaborators of the routes, handed in with FastAPI `Depends`.

Each provider returns the real collaborator. A test replaces a provider in `app.dependency_overrides` with a
hand-written fake, so a route never reaches for a module-level singleton itself.
"""

import tempfile
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Annotated, Any

import httpx
from fastapi import Depends, Request

from app.config import Settings
from app.control.contracts import ControlAccess
from app.frame_rate import FrameRates
from app.gcode_meta import extract_gcode_meta
from app.health.contracts import HiddenRowsRepository, SystemFaultRepository
from app.influx import InfluxClient
from app.moonraker import MoonrakerClient
from app.ports import CachePort, DatabasePort, EnergyReadingsPort, PrinterClientPort
from app.power.contracts import (
    AutoPowerOff,
    AutoPowerOffSettingsService,
    PowerSequence,
    PrinterPower,
)
from app.projects.contracts import ProjectRepository
from app.push_client import PushNotifier
from app.routes.thumbnail_cache import ThumbnailCache
from app.server_sent_events import SSEHub
from app.spools.contracts import PrintSpools, SpoolRepository
from app.upload_limits import UploadLimits

CHUNK_DIRECTORY = Path(tempfile.gettempdir()) / "printer_chunks"


def provide_settings(request: Request) -> Settings:
    return request.app.state.settings


def provide_moonraker(request: Request) -> PrinterClientPort:
    return request.app.state.moonraker


def provide_influx(request: Request) -> InfluxClient:
    return request.app.state.influx


def provide_home_assistant(request: Request) -> EnergyReadingsPort:
    return request.app.state.home_assistant


def provide_control_access(request: Request) -> ControlAccess:
    return request.app.state.control_access


def provide_event_hub(request: Request) -> SSEHub:
    return request.app.state.event_hub


def provide_auto_power_off(request: Request) -> AutoPowerOff:
    return request.app.state.auto_power_off


def provide_frame_rates(request: Request) -> FrameRates:
    return request.app.state.frame_rates


def provide_auto_power_off_settings(request: Request) -> AutoPowerOffSettingsService:
    return request.app.state.auto_power_off_settings


def provide_printer_power(request: Request) -> PrinterPower:
    return request.app.state.printer_power


def provide_push_notifier(request: Request) -> PushNotifier:
    return request.app.state.push_notifier


def provide_power_sequence(request: Request) -> PowerSequence:
    return request.app.state.power_sequence


def provide_now() -> datetime:
    return datetime.now(UTC)


def provide_database(request: Request) -> DatabasePort:
    return request.app.state.database


def provide_system_fault_repository(request: Request) -> SystemFaultRepository:
    return request.app.state.system_fault_repository


def provide_hidden_rows_repository(request: Request) -> HiddenRowsRepository:
    return request.app.state.hidden_rows_repository


def provide_spool_repository(request: Request) -> SpoolRepository:
    return request.app.state.spool_repository


def provide_project_repository(request: Request) -> ProjectRepository:
    return request.app.state.project_repository


def provide_print_spools(request: Request) -> PrintSpools:
    return request.app.state.print_spools


def provide_cache(request: Request) -> CachePort:
    return request.app.state.cache


def provide_gcode_meta_reader(
    moonraker: MoonrakerClient = Depends(provide_moonraker),
) -> Callable[[str], Awaitable[dict[str, Any]]]:
    return partial(extract_gcode_meta, moonraker=moonraker)


def provide_uploads_directory(app_settings: Settings = Depends(provide_settings)) -> Path:
    return Path(app_settings.uploads_dir)


def provide_chunk_directory() -> Path:
    return CHUNK_DIRECTORY


def provide_upload_limits(app_settings: Settings = Depends(provide_settings)) -> UploadLimits:
    return UploadLimits.from_settings(app_settings)


def provide_photos_directory(app_settings: Settings = Depends(provide_settings)) -> Path:
    return Path(app_settings.database_path).parent / "photos"


def provide_thumbnail_cache(request: Request) -> ThumbnailCache:
    return request.app.state.thumbnail_cache


def provide_http_client_factory() -> Callable[..., httpx.AsyncClient]:
    return httpx.AsyncClient


def provide_printer_client_factory(
    moonraker: MoonrakerClient = Depends(provide_moonraker),
) -> Callable[..., httpx.AsyncClient]:
    """Clients for the printer's host: they fail at once while the printer is known to be off."""
    return moonraker.http_client


AppSettings = Annotated[Settings, Depends(provide_settings)]
Moonraker = Annotated[MoonrakerClient, Depends(provide_moonraker)]
Influx = Annotated[InfluxClient, Depends(provide_influx)]
HomeAssistant = Annotated[EnergyReadingsPort, Depends(provide_home_assistant)]
AutoPowerOffControl = Annotated[AutoPowerOff, Depends(provide_auto_power_off)]
FrameRatesControl = Annotated[FrameRates, Depends(provide_frame_rates)]
AutoPowerOffSettingsControl = Annotated[AutoPowerOffSettingsService, Depends(provide_auto_power_off_settings)]
PrinterPowerControl = Annotated[PrinterPower, Depends(provide_printer_power)]
PowerSequenceControl = Annotated[PowerSequence, Depends(provide_power_sequence)]
EventHub = Annotated[SSEHub, Depends(provide_event_hub)]
Now = Annotated[datetime, Depends(provide_now)]
Database = Annotated[DatabasePort, Depends(provide_database)]
PushNotifierControl = Annotated[PushNotifier, Depends(provide_push_notifier)]
SpoolStore = Annotated[SpoolRepository, Depends(provide_spool_repository)]
ProjectStore = Annotated[ProjectRepository, Depends(provide_project_repository)]
Cache = Annotated[CachePort, Depends(provide_cache)]
GcodeMetaReader = Annotated[Callable[[str], Awaitable[dict[str, Any]]], Depends(provide_gcode_meta_reader)]
ThumbnailStore = Annotated[ThumbnailCache, Depends(provide_thumbnail_cache)]
HttpClientFactory = Annotated[Callable[..., httpx.AsyncClient], Depends(provide_http_client_factory)]
PrinterClientFactory = Annotated[Callable[..., httpx.AsyncClient], Depends(provide_printer_client_factory)]
UploadsDirectory = Annotated[Path, Depends(provide_uploads_directory)]
PhotosDirectory = Annotated[Path, Depends(provide_photos_directory)]
ChunkDirectory = Annotated[Path, Depends(provide_chunk_directory)]
ChunkLimits = Annotated[UploadLimits, Depends(provide_upload_limits)]
