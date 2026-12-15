import importlib.util
import json
from datetime import UTC, datetime

import httpx
import pytest

from app import home_assistant
from app.config import Settings, settings
from app.routes import control
from tests.route_fakes import FakeHomeAssistant, FakePrinterPower, recording_client_factory
from tests.settings_fakes import isolated_settings


def configure(monkeypatch, **names: str) -> None:
    for name, value in names.items():
        monkeypatch.setattr(settings, name, value)


class FakeInflux:
    def __init__(self, average_price: float | None = None) -> None:
        self.average_price = average_price
        self.written: list[tuple[datetime, float]] = []

    async def query_avg_price_between(self, start, end):
        return self.average_price

    async def write_electricity_price(self, moment: datetime, price: float) -> None:
        self.written.append((moment, price))


def test_the_sensors_and_the_switch_have_defaults_for_a_plain_setup(monkeypatch) -> None:
    for name in ("HA_POWER_SENSOR", "HA_PRICE_SENSOR", "HA_POWER_SWITCH", "HA_ENERGY_SENSORS"):
        monkeypatch.delenv(name, raising=False)
    defaults = Settings(_env_file=None)
    assert defaults.ha_power_sensor == "sensor.3d_printer_power"
    assert defaults.ha_price_sensor == "sensor.electricity_price_all_in"
    assert defaults.ha_power_switch == "switch.3d_printer"
    assert defaults.ha_energy_sensors == "sensor.3d_printer_energy"


def test_the_names_come_from_the_environment(monkeypatch) -> None:
    monkeypatch.setenv("HA_POWER_SENSOR", "sensor.plug_power")
    monkeypatch.setenv("HA_PRICE_SENSOR", "sensor.tariff")
    monkeypatch.setenv("HA_POWER_SWITCH", "switch.plug")
    monkeypatch.setenv("HA_ENERGY_SENSORS", "sensor.plug_energy")
    mapped = Settings(_env_file=None)
    assert (mapped.ha_power_sensor, mapped.ha_price_sensor) == ("sensor.plug_power", "sensor.tariff")
    assert (mapped.ha_power_switch, mapped.ha_energy_sensors) == ("switch.plug", "sensor.plug_energy")


def test_the_energy_sensors_are_a_comma_separated_list_oldest_first(monkeypatch) -> None:
    configure(monkeypatch, ha_energy_sensors=" sensor.old_plug , sensor.new_plug ,, ")
    assert home_assistant.energy_sensor_ids() == ["sensor.old_plug", "sensor.new_plug"]


async def test_the_current_power_is_read_from_the_configured_sensor(monkeypatch) -> None:
    asked: list[str] = []

    async def fake_state(entity_id: str) -> dict:
        asked.append(entity_id)
        return {"state": "112.5"}

    configure(monkeypatch, ha_power_sensor="sensor.plug_power")
    assert await home_assistant.get_current_power(read_state=fake_state) == 112.5
    assert asked == ["sensor.plug_power"]


async def test_the_current_price_is_read_from_the_configured_sensor(monkeypatch) -> None:
    asked: list[str] = []

    async def fake_state(entity_id: str) -> dict:
        asked.append(entity_id)
        return {"state": "0.27"}

    configure(monkeypatch, ha_price_sensor="sensor.tariff")
    assert await home_assistant.get_current_price(read_state=fake_state) == 0.27
    assert asked == ["sensor.tariff"]


async def test_the_power_history_is_read_from_the_configured_sensor(monkeypatch) -> None:
    asked: list[str] = []

    async def fake_history(entity_id: str, start, end) -> list:
        asked.append(entity_id)
        return []

    configure(monkeypatch, ha_power_sensor="sensor.plug_power")
    monkeypatch.setattr(home_assistant, "get_history", fake_history)
    await home_assistant.avg_power_over(datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC))
    assert asked == ["sensor.plug_power"]


async def test_the_price_history_is_read_from_the_configured_sensor_when_influx_has_none(monkeypatch) -> None:
    asked: list[str] = []

    async def fake_history(entity_id: str, start, end) -> list:
        asked.append(entity_id)
        return []

    configure(monkeypatch, ha_price_sensor="sensor.tariff")
    await home_assistant.avg_price_over(
        datetime(2026, 1, 1, tzinfo=UTC),
        datetime(2026, 1, 2, tzinfo=UTC),
        influx_client=FakeInflux(average_price=None),
        read_history=fake_history,
    )
    assert asked == ["sensor.tariff"]


async def test_the_energy_statistics_ask_for_the_configured_sensors(monkeypatch) -> None:
    asked: list[list[str]] = []

    async def fake_statistics(statistic_ids: list[str], start, end) -> dict:
        asked.append(statistic_ids)
        return {}

    configure(monkeypatch, ha_energy_sensors="sensor.old_plug,sensor.new_plug")
    monkeypatch.setattr(home_assistant, "_ws_statistics_during_period", fake_statistics)
    assert (
        await home_assistant.energy_used_kwh(datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC)) is None
    )
    assert asked == [["sensor.old_plug", "sensor.new_plug"]]


async def test_the_power_switch_is_the_configured_one() -> None:
    requests: list[httpx.Request] = []
    app_settings = isolated_settings(ha_power_switch="switch.plug")
    create_client = recording_client_factory(requests)
    await control.power_on(create_client, FakeHomeAssistant(), app_settings)
    await control.power_off(create_client, FakeHomeAssistant(), FakePrinterPower(), app_settings)
    assert [(request.url.path, json.loads(request.content)) for request in requests] == [
        ("/api/services/homeassistant/turn_on", {"entity_id": "switch.plug"}),
        ("/api/services/homeassistant/turn_off", {"entity_id": "switch.plug"}),
    ]


async def test_the_current_price_is_recorded_in_influx_when_it_is_known() -> None:
    fake_influx = FakeInflux()

    async def fake_price() -> float:
        return 0.21

    await home_assistant.record_current_price(read_price=fake_price, influx_client=fake_influx)
    assert [price for _moment, price in fake_influx.written] == [0.21]


async def test_a_negative_price_is_recorded_in_influx() -> None:
    fake_influx = FakeInflux()

    async def negative_price() -> float:
        return -0.05

    await home_assistant.record_current_price(read_price=negative_price, influx_client=fake_influx)
    assert [price for _moment, price in fake_influx.written] == [-0.05]


async def test_nothing_is_recorded_when_the_price_cannot_be_read() -> None:
    fake_influx = FakeInflux()

    async def no_price() -> float:
        raise httpx.ConnectError("Home Assistant is down")

    with pytest.raises(httpx.ConnectError):
        await home_assistant.record_current_price(read_price=no_price, influx_client=fake_influx)
    assert fake_influx.written == []


async def test_a_negative_average_price_from_influx_is_used() -> None:
    async def no_history(entity_id: str, start, end) -> list:
        raise AssertionError("history must not be asked when influx has an average")

    average = await home_assistant.avg_price_over(
        datetime(2026, 1, 1, tzinfo=UTC),
        datetime(2026, 1, 2, tzinfo=UTC),
        influx_client=FakeInflux(average_price=-0.02),
        read_history=no_history,
    )
    assert average == -0.02


def test_the_nord_pool_backfill_is_gone() -> None:
    assert importlib.util.find_spec("app.nordpool") is None


async def failing_state(entity_id: str) -> dict:
    raise httpx.ConnectError("Home Assistant is down")


async def unavailable_state(entity_id: str) -> dict:
    return {"state": "unavailable"}


async def test_an_unreachable_home_assistant_is_not_read_as_zero_watts() -> None:
    with pytest.raises(httpx.ConnectError):
        await home_assistant.get_current_power(read_state=failing_state)


async def test_an_unavailable_power_sensor_is_not_read_as_zero_watts() -> None:
    with pytest.raises(ValueError):
        await home_assistant.get_current_power(read_state=unavailable_state)


async def test_an_unreachable_home_assistant_is_not_read_as_a_price_of_zero() -> None:
    with pytest.raises(httpx.ConnectError):
        await home_assistant.get_current_price(read_state=failing_state)


async def test_a_zero_watt_reading_is_still_zero_watts() -> None:
    async def idle_state(entity_id: str) -> dict:
        return {"state": "0.0"}

    assert await home_assistant.get_current_power(read_state=idle_state) == 0.0
