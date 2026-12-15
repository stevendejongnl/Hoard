"""The services that need the database are built from one Database and kept on the app."""

from fastapi import FastAPI, Request

from app.auto_power_off import AutoPowerOff
from app.cache import RedisCache
from app.db import Database
from app.push_client import PushNotifier
from app.recorder import PrintRecorder
from app.routes.dependencies import provide_cache
from app.server_sent_events import PrinterStateTracker
from app.services import install_services


def test_the_services_are_kept_on_the_state_of_the_app():
    application = FastAPI()
    database = Database("unused.db")
    install_services(application, database)
    state = application.state
    assert state.database is database
    assert isinstance(state.push_notifier, PushNotifier)
    assert isinstance(state.print_recorder, PrintRecorder)
    assert isinstance(state.auto_power_off, AutoPowerOff)
    assert isinstance(state.printer_state_tracker, PrinterStateTracker)


def test_the_services_read_the_database_that_was_installed():
    application = FastAPI()
    database = Database("unused.db")
    install_services(application, database)
    assert application.state.push_notifier.database is database
    assert application.state.print_recorder.database is database


def test_installing_again_replaces_every_service():
    application = FastAPI()
    install_services(application, Database("first.db"))
    first_recorder = application.state.print_recorder
    install_services(application, Database("second.db"))
    assert application.state.print_recorder is not first_recorder
    assert application.state.print_recorder.database.path == "second.db"


class FakeCache:
    async def get_or_set(self, key, load, ttl):
        return await load()

    async def invalidate(self, *keys):
        return None

    async def invalidate_prefix(self, prefix):
        return None


def test_the_cache_is_built_once_and_kept_on_the_state_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"))
    assert isinstance(application.state.cache, RedisCache)


def test_a_given_cache_is_the_one_kept_on_the_state_of_the_app():
    application = FastAPI()
    cache = FakeCache()
    install_services(application, Database("unused.db"), cache=cache)
    assert application.state.cache is cache


def test_the_provider_hands_out_the_cache_of_the_app():
    application = FastAPI()
    cache = FakeCache()
    install_services(application, Database("unused.db"), cache=cache)
    request = Request({"type": "http", "app": application})
    assert provide_cache(request) is cache
