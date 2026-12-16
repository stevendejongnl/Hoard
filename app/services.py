"""The services that need the database: built from one Database and kept on the state of the app."""

from functools import partial

from fastapi import FastAPI

from app.cache import RedisCache
from app.config import Settings
from app.control.composition import SqliteControlLayoutRepository, build_control_access
from app.db import Database
from app.frame_rate import FrameRates
from app.health.composition import (
    SqliteHiddenRowsRepository,
    SqliteSystemFaultRepository,
    build_system_overview,
)
from app.home_assistant import HomeAssistantClient
from app.influx import InfluxClient
from app.platform.moonraker.client import MoonrakerClient
from app.ports import CachePort
from app.power.composition import (
    SqliteAutoPowerOffSettingsStore,
    build_auto_power_off,
    build_power_sequence,
)
from app.power.contracts import AutoPowerOffSettingsService, PrinterPower
from app.printing.composition import (
    PrinterStateTracker,
    SqlitePrintDetailCounts,
    SqlitePrintJobRepository,
    SqlitePrintPhotoRepository,
    ThumbnailCache,
    printing_adapters,
)
from app.projects.composition import SqliteProjectRepository, fetch_og, project_adapters
from app.push_client import PushNotifier
from app.recorder import PrintRecorder
from app.server_sent_events import SSEHub
from app.spools.composition import SqliteSpoolRepository
from app.spools.contracts import PrintSpools


def install_control(application: FastAPI, database: Database) -> None:
    application.state.control_layouts = SqliteControlLayoutRepository(database)


def install_context_stores(application: FastAPI, database: Database) -> None:
    install_control(application, database)
    install_health(application, database)
    install_printing(application, database)
    install_projects(application, database)


def install_health(application: FastAPI, database: Database) -> None:
    application.state.system_fault_repository = SqliteSystemFaultRepository(database)
    application.state.hidden_rows_repository = SqliteHiddenRowsRepository(database)
    application.state.system_overview_factory = build_system_overview


def install_printing(application: FastAPI, database: Database) -> None:
    application.state.print_job_repository = SqlitePrintJobRepository(database)
    application.state.print_photo_repository = SqlitePrintPhotoRepository(database)
    application.state.print_detail_counts = SqlitePrintDetailCounts(database)
    application.state.thumbnail_cache = ThumbnailCache()
    application.state.printing_adapters = printing_adapters()


def install_projects(application: FastAPI, database: Database) -> None:
    application.state.project_repository = SqliteProjectRepository(database)
    application.state.link_reader = fetch_og
    application.state.project_adapters = project_adapters()


def install_services(
    application: FastAPI, database: Database, app_settings: Settings, cache: CachePort | None = None
) -> None:
    cache = cache or RedisCache()
    push_notifier = PushNotifier(database, app_settings)
    spool_repository = SqliteSpoolRepository(database)
    print_spools = PrintSpools(spool_repository, cache)
    event_hub = SSEHub()
    auto_power_off_settings = AutoPowerOffSettingsService(SqliteAutoPowerOffSettingsStore(database))
    moonraker = MoonrakerClient(app_settings)
    printer_power = PrinterPower(moonraker)
    influx = InfluxClient(app_settings)
    home_assistant = HomeAssistantClient(influx, app_settings)
    application.state.settings = app_settings
    application.state.event_hub = event_hub
    application.state.control_access = build_control_access(partial(event_hub.broadcast, "control_access"))
    application.state.influx = influx
    application.state.moonraker = moonraker
    application.state.home_assistant = home_assistant
    application.state.printer_power = printer_power
    application.state.power_sequence = build_power_sequence(
        moonraker, printer_power, home_assistant, event_hub, app_settings
    )
    application.state.database = database
    application.state.cache = cache
    application.state.spool_repository = spool_repository
    application.state.print_spools = print_spools
    install_context_stores(application, database)
    application.state.push_notifier = push_notifier
    application.state.print_recorder = PrintRecorder(
        moonraker_client=moonraker,
        home_assistant=home_assistant,
        event_hub=event_hub,
        influx_client=influx,
        print_jobs=application.state.print_job_repository,
        print_photos=application.state.print_photo_repository,
        print_spools=print_spools,
        projects=application.state.project_repository,
        cache_store=cache,
        app_settings=app_settings,
    )
    application.state.auto_power_off_settings = auto_power_off_settings
    application.state.auto_power_off = build_auto_power_off(
        auto_power_off_settings, moonraker, printer_power, event_hub, app_settings
    )
    application.state.printer_state_tracker = PrinterStateTracker(
        push_notifier, event_hub, fetch_file_metadata=moonraker.get_file_metadata
    )
    application.state.frame_rates = FrameRates()
