import importlib.util
import json
from datetime import UTC, datetime

import httpx
import pytest

from app import home_assistant
from app.routes import control
from tests.route_fakes import FakeHomeAssistant, FakePrinterPower, recording_client_factory
from tests.settings_fakes import isolated_settings


class FakeInflux:
    def __init__(self, average_price: float | None = None) -> None:
        self.average_price = average_price
        self.written: list[tuple[datetime, float]] = []

    async def query_avg_price_between(self, start, end):
        return self.average_price

    async def write_electricity_price(self, moment: datetime, price: float) -> None:
        self.written.append((moment, price))


def test_the_energy_sensors_are_a_comma_separated_list_oldest_first() -> None:
    app_settings = isolated_settings(ha_energy_sensors=" sensor.old_plug , sensor.new_plug ,, ")
    assert home_assistant.energy_sensor_ids(app_settings) == ["sensor.old_plug", "sensor.new_plug"]


def states_by_sensor(values: dict[str, str]):
    async def read_state(entity_id: str) -> dict:
        return {"state": values[entity_id]}

    return read_state


def history_by_sensor(histories: dict[str, list[dict]]):
    async def read_history(entity_id: str, start, end) -> list:
        return histories[entity_id]

    return read_history


def two_hour_history(first: str, second: str) -> list[dict]:
    return [
        {"state": first, "last_changed": "2026-01-01T00:00:00Z"},
        {"state": second, "last_changed": "2026-01-01T01:00:00Z"},
    ]


WINDOW = (datetime(2026, 1, 1, 0, 0, tzinfo=UTC), datetime(2026, 1, 1, 2, 0, tzinfo=UTC))


async def test_the_current_power_is_the_state_of_the_configured_sensor_and_not_of_another() -> None:
    read_state = states_by_sensor({"sensor.plug_power": "112.5", "sensor.3d_printer_power": "999"})
    app_settings = isolated_settings(ha_power_sensor="sensor.plug_power")
    assert await home_assistant.get_current_power(read_state=read_state, app_settings=app_settings) == 112.5


async def test_the_current_price_is_the_state_of_the_configured_sensor_and_not_of_another() -> None:
    read_state = states_by_sensor({"sensor.tariff": "0.27", "sensor.electricity_price_all_in": "9.9"})
    app_settings = isolated_settings(ha_price_sensor="sensor.tariff")
    assert await home_assistant.get_current_price(read_state=read_state, app_settings=app_settings) == 0.27


async def test_the_average_power_is_weighted_by_time_over_the_history_of_the_configured_sensor() -> None:
    read_history = history_by_sensor(
        {"sensor.plug_power": two_hour_history("100", "300"), "sensor.3d_printer_power": two_hour_history("1", "1")}
    )
    average = await home_assistant.avg_power_over(
        *WINDOW, read_history=read_history, app_settings=isolated_settings(ha_power_sensor="sensor.plug_power")
    )
    assert average == 200.0


async def test_the_average_price_comes_from_the_history_of_the_configured_sensor_when_influx_has_none() -> None:
    read_history = history_by_sensor(
        {
            "sensor.tariff": two_hour_history("0.10", "0.30"),
            "sensor.electricity_price_all_in": two_hour_history("9", "9"),
        }
    )
    average = await home_assistant.avg_price_over(
        *WINDOW,
        influx_client=FakeInflux(average_price=None),
        read_history=read_history,
        app_settings=isolated_settings(ha_price_sensor="sensor.tariff"),
    )
    assert average == pytest.approx(0.2)


async def test_the_energy_used_is_the_difference_of_the_first_configured_sensor_that_brackets_the_window() -> None:
    start, end = WINDOW

    async def read_statistics(statistic_ids: list[str], first, last) -> dict:
        assert statistic_ids == ["sensor.old_plug", "sensor.new_plug"]
        return {
            "sensor.old_plug": [],
            "sensor.new_plug": [
                {"sum": 10.0, "end": start.timestamp() * 1000},
                {"sum": 12.5, "end": end.timestamp() * 1000},
            ],
        }

    app_settings = isolated_settings(ha_energy_sensors="sensor.old_plug,sensor.new_plug")
    energy = await home_assistant.energy_used_kwh(
        start, end, read_statistics=read_statistics, app_settings=app_settings
    )
    assert energy == 2.5


async def test_no_energy_is_reported_when_none_of_the_configured_sensors_has_statistics() -> None:
    async def no_statistics(statistic_ids: list[str], first, last) -> dict:
        return {}

    app_settings = isolated_settings(ha_energy_sensors="sensor.old_plug,sensor.new_plug")
    assert (
        await home_assistant.energy_used_kwh(*WINDOW, read_statistics=no_statistics, app_settings=app_settings) is None
    )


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
