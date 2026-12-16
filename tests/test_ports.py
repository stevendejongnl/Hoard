from typing import get_type_hints

from app import home_assistant
from app.cache import RedisCache
from app.db import Database
from app.platform.moonraker.client import MoonrakerClient
from app.ports import DatabasePort, EnergyReadingsPort, PrinterClientPort
from app.routes import dependencies
from app.shared.application.ports import Cache


class FakeEnergyReadings:
    async def avg_power_over(self, start, end):
        return 0.0

    async def avg_price_over(self, start, end):
        return 0.0

    async def avg_price_hours(self):
        return 0.0

    async def energy_used_kwh(self, start, end):
        return 0.0

    async def get_state(self, entity_id):
        return {}


class FakeCache:
    async def get_or_set(self, key, ttl, loader):
        return await loader()

    async def invalidate(self, *keys):
        return None

    async def invalidate_prefix(self, prefix):
        return None


def return_type(provider) -> type:
    return get_type_hints(provider)["return"]


def test_the_real_database_and_printer_client_follow_their_ports():
    assert issubclass(Database, DatabasePort)
    assert issubclass(MoonrakerClient, PrinterClientPort)


def test_a_hand_written_fake_follows_the_energy_and_cache_ports():
    assert isinstance(FakeEnergyReadings(), EnergyReadingsPort)
    assert isinstance(FakeCache(), Cache)


def test_the_providers_are_annotated_with_the_ports():
    assert return_type(dependencies.provide_database) is DatabasePort
    assert return_type(dependencies.provide_moonraker) is PrinterClientPort
    assert return_type(dependencies.provide_home_assistant) is EnergyReadingsPort
    assert return_type(dependencies.provide_cache) is Cache


def test_the_redis_cache_and_the_home_assistant_module_follow_their_ports():
    assert isinstance(RedisCache(), Cache)
    assert isinstance(home_assistant, EnergyReadingsPort)
