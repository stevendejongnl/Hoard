import pytest

from app.power.application.auto_power_off_settings import AutoPowerOffSettingsService
from app.power.domain.auto_power_off import AutoPowerOffSettings, InvalidAutoPowerOffSettingsError
from app.power.infrastructure.in_memory_auto_power_off_settings import InMemoryAutoPowerOffSettingsStore


@pytest.fixture
def store() -> InMemoryAutoPowerOffSettingsStore:
    return InMemoryAutoPowerOffSettingsStore()


@pytest.fixture
def service(store) -> AutoPowerOffSettingsService:
    return AutoPowerOffSettingsService(store)


async def test_without_stored_values_the_settings_are_the_defaults(service):
    assert await service.show() == AutoPowerOffSettings()


async def test_a_change_is_kept_and_shown(service, store):
    changed = await service.change({"idle_minutes": 15, "enabled": False})
    assert changed == AutoPowerOffSettings(enabled=False, idle_minutes=15)
    assert await store.load_values() == {"idle_minutes": 15, "enabled": False}


async def test_a_change_that_makes_no_sense_is_refused_and_not_kept(service, store):
    with pytest.raises(InvalidAutoPowerOffSettingsError):
        await service.change({"idle_minutes": 0})
    assert await store.load_values() == {}


async def test_a_stored_value_that_makes_no_sense_shows_the_defaults(service, store):
    await store.save_values({"idle_minutes": 99999})
    assert await service.show() == AutoPowerOffSettings()


async def test_a_stored_value_that_makes_no_sense_is_an_error_for_the_timer(service, store):
    await store.save_values({"idle_minutes": 99999})
    with pytest.raises(InvalidAutoPowerOffSettingsError):
        await service.load()


async def test_the_timer_loads_the_stored_settings(service, store):
    await store.save_values({"idle_minutes": 5})
    assert await service.load() == AutoPowerOffSettings(idle_minutes=5)
