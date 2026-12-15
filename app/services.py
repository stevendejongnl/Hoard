"""The services that need the database: built from one Database and kept on the state of the app."""

from fastapi import FastAPI

from app.auto_power_off_setup import build_auto_power_off
from app.cache import RedisCache
from app.db import Database
from app.frame_rate import FrameRates
from app.ports import CachePort
from app.push_client import PushNotifier
from app.recorder import PrintRecorder
from app.routes.thumbnail_cache import ThumbnailCache
from app.server_sent_events import PrinterStateTracker


def install_services(application: FastAPI, database: Database, cache: CachePort | None = None) -> None:
    cache = cache or RedisCache()
    push_notifier = PushNotifier(database)
    application.state.database = database
    application.state.cache = cache
    application.state.push_notifier = push_notifier
    application.state.print_recorder = PrintRecorder(database=database, cache_store=cache)
    application.state.auto_power_off = build_auto_power_off(database)
    application.state.printer_state_tracker = PrinterStateTracker(push_notifier)
    application.state.thumbnail_cache = ThumbnailCache()
    application.state.frame_rates = FrameRates()
