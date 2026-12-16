"""The services that need the database are built from one Database and kept on the app."""

from fastapi import FastAPI, Request

from app.bootstrap.services import install_services
from app.cache import RedisCache
from app.control.contracts import ControlAccess
from app.db import Database
from app.frame_rate import FrameRates
from app.home_assistant import HomeAssistantClient
from app.influx import InfluxClient
from app.platform.moonraker.client import MoonrakerClient
from app.power.contracts import AutoPowerOff, PowerSequence, PrinterPower
from app.printing.composition import PrinterStateTracker, PrintRecorder, ThumbnailCache
from app.printing.interface.dependencies import provide_thumbnail_cache
from app.push_client import PushNotifier
from app.routes.dependencies import (
    provide_cache,
    provide_control_access,
    provide_event_hub,
    provide_frame_rates,
    provide_home_assistant,
    provide_influx,
    provide_moonraker,
    provide_power_sequence,
    provide_printer_power,
)
from app.server_sent_events import SSEHub
from tests.settings_fakes import isolated_settings


def test_the_services_are_kept_on_the_state_of_the_app():
    application = FastAPI()
    database = Database("unused.db")
    install_services(application, database, isolated_settings())
    state = application.state
    assert state.database is database
    assert isinstance(state.push_notifier, PushNotifier)
    assert isinstance(state.print_recorder, PrintRecorder)
    assert isinstance(state.auto_power_off, AutoPowerOff)
    assert isinstance(state.printer_state_tracker, PrinterStateTracker)


def test_the_settings_are_kept_on_the_state_of_the_app():
    application = FastAPI()
    given_settings = isolated_settings(moonraker_url="http://given-printer")
    install_services(application, Database("unused.db"), given_settings)
    assert application.state.settings is given_settings
    assert application.state.moonraker.base_url == "http://given-printer"


def test_the_services_read_the_database_that_was_installed():
    application = FastAPI()
    database = Database("unused.db")
    install_services(application, database, isolated_settings())
    assert application.state.push_notifier.database is database
    assert application.state.history_reconciler.print_jobs.connections is database
    assert application.state.history_reconciler.print_photos.connections is database


def test_installing_again_replaces_every_service():
    application = FastAPI()
    install_services(application, Database("first.db"), isolated_settings())
    first_recorder = application.state.print_recorder
    install_services(application, Database("second.db"), isolated_settings())
    assert application.state.print_recorder is not first_recorder
    assert application.state.history_reconciler.print_jobs.connections.path == "second.db"
    assert application.state.history_reconciler.print_photos.connections.path == "second.db"


class FakeCache:
    async def get_or_set(self, key, load, ttl):
        return await load()

    async def invalidate(self, *keys):
        return None

    async def invalidate_prefix(self, prefix):
        return None


def test_the_cache_is_built_once_and_kept_on_the_state_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    assert isinstance(application.state.cache, RedisCache)


def test_a_given_cache_is_the_one_kept_on_the_state_of_the_app():
    application = FastAPI()
    cache = FakeCache()
    install_services(application, Database("unused.db"), isolated_settings(), cache=cache)
    assert application.state.cache is cache


def test_the_provider_hands_out_the_cache_of_the_app():
    application = FastAPI()
    cache = FakeCache()
    install_services(application, Database("unused.db"), isolated_settings(), cache=cache)
    request = Request({"type": "http", "app": application})
    assert provide_cache(request) is cache


def test_the_thumbnail_cache_and_the_frame_rates_are_built_once_and_kept_on_the_state_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    assert isinstance(application.state.thumbnail_cache, ThumbnailCache)
    assert isinstance(application.state.frame_rates, FrameRates)


def test_installing_again_builds_a_new_thumbnail_cache_and_new_frame_rates():
    application = FastAPI()
    install_services(application, Database("first.db"), isolated_settings())
    first_cache = application.state.thumbnail_cache
    first_rates = application.state.frame_rates
    install_services(application, Database("second.db"), isolated_settings())
    assert application.state.thumbnail_cache is not first_cache
    assert application.state.frame_rates is not first_rates


def test_the_providers_hand_out_the_thumbnail_cache_and_the_frame_rates_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    request = Request({"type": "http", "app": application})
    assert provide_thumbnail_cache(request) is application.state.thumbnail_cache
    assert provide_frame_rates(request) is application.state.frame_rates


def test_the_moonraker_client_the_printer_power_and_the_power_sequence_are_built_once_and_kept_on_the_state():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    assert isinstance(application.state.moonraker, MoonrakerClient)
    assert isinstance(application.state.printer_power, PrinterPower)
    assert isinstance(application.state.power_sequence, PowerSequence)


def test_installing_again_builds_a_new_moonraker_client():
    application = FastAPI()
    install_services(application, Database("first.db"), isolated_settings())
    first_client = application.state.moonraker
    install_services(application, Database("second.db"), isolated_settings())
    assert application.state.moonraker is not first_client


def test_the_providers_hand_out_the_moonraker_client_the_printer_power_and_the_power_sequence_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    request = Request({"type": "http", "app": application})
    assert provide_moonraker(request) is application.state.moonraker
    assert provide_printer_power(request) is application.state.printer_power
    assert provide_power_sequence(request) is application.state.power_sequence


def test_the_home_assistant_client_is_built_once_and_kept_on_the_state_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    assert isinstance(application.state.home_assistant, HomeAssistantClient)


def test_installing_again_builds_a_new_home_assistant_client():
    application = FastAPI()
    install_services(application, Database("first.db"), isolated_settings())
    first_client = application.state.home_assistant
    install_services(application, Database("second.db"), isolated_settings())
    assert application.state.home_assistant is not first_client


def test_the_provider_hands_out_the_home_assistant_client_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    request = Request({"type": "http", "app": application})
    assert provide_home_assistant(request) is application.state.home_assistant


def test_the_influx_client_is_built_once_and_kept_on_the_state_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    assert isinstance(application.state.influx, InfluxClient)


def test_installing_again_builds_a_new_influx_client():
    application = FastAPI()
    install_services(application, Database("first.db"), isolated_settings())
    first_client = application.state.influx
    install_services(application, Database("second.db"), isolated_settings())
    assert application.state.influx is not first_client


def test_the_provider_hands_out_the_influx_client_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    request = Request({"type": "http", "app": application})
    assert provide_influx(request) is application.state.influx


def test_the_event_hub_is_built_once_and_kept_on_the_state_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    assert isinstance(application.state.event_hub, SSEHub)


def test_installing_again_builds_a_new_event_hub():
    application = FastAPI()
    install_services(application, Database("first.db"), isolated_settings())
    first_hub = application.state.event_hub
    install_services(application, Database("second.db"), isolated_settings())
    assert application.state.event_hub is not first_hub


def test_the_provider_hands_out_the_event_hub_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    request = Request({"type": "http", "app": application})
    assert provide_event_hub(request) is application.state.event_hub


def test_the_services_that_announce_events_hold_the_event_hub_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    state = application.state
    assert state.printer_state_tracker._hub is state.event_hub
    assert state.history_reconciler.recording.events is state.event_hub


def test_the_control_access_is_built_once_and_kept_on_the_state_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    assert isinstance(application.state.control_access, ControlAccess)


def test_installing_again_builds_a_new_control_access():
    application = FastAPI()
    install_services(application, Database("first.db"), isolated_settings())
    first_access = application.state.control_access
    install_services(application, Database("second.db"), isolated_settings())
    assert application.state.control_access is not first_access


def test_the_provider_hands_out_the_control_access_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    request = Request({"type": "http", "app": application})
    assert provide_control_access(request) is application.state.control_access


async def test_a_request_for_control_access_is_announced_on_the_event_hub_of_the_app():
    application = FastAPI()
    install_services(application, Database("unused.db"), isolated_settings())
    await application.state.control_access.request("claude", "level the bed")
    announced = application.state.event_hub.last_value("control_access")
    assert [item["client"] for item in announced["pending"]] == ["claude"]
