"""The Home Assistant client holds the InfluxDB client it reads prices from and writes them to."""

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

from app.home_assistant import HomeAssistantClient
from app.ports import EnergyReadingsPort

START = datetime(2026, 1, 1, tzinfo=UTC)
END = datetime(2026, 1, 2, tzinfo=UTC)
SETTINGS = SimpleNamespace(ha_power_sensor="sensor.power", ha_price_sensor="sensor.price", ha_energy_sensors="")


class FakeInflux:
    def __init__(self, average_price: float | None = None) -> None:
        self.average_price = average_price
        self.asked: list[tuple[datetime, datetime]] = []
        self.written: list[tuple[datetime, float]] = []

    async def query_avg_price_between(self, start: datetime, end: datetime) -> float | None:
        self.asked.append((start, end))
        return self.average_price

    async def write_electricity_price(self, moment: datetime, price: float) -> None:
        self.written.append((moment, price))


class FakeStates:
    def __init__(self, states: dict[str, str]) -> None:
        self.states = states
        self.asked: list[str] = []

    async def read(self, entity_id: str) -> dict[str, Any]:
        self.asked.append(entity_id)
        return {"state": self.states[entity_id]}


def build_client(influx: FakeInflux, states: FakeStates | None = None) -> HomeAssistantClient:
    return HomeAssistantClient(influx_client=influx, read_state=(states or FakeStates({})).read, app_settings=SETTINGS)


def test_the_client_follows_the_energy_readings_port() -> None:
    assert isinstance(build_client(FakeInflux()), EnergyReadingsPort)


async def test_the_average_price_of_a_window_comes_from_the_influx_client_it_holds() -> None:
    influx = FakeInflux(average_price=0.25)
    assert await build_client(influx).avg_price_over(START, END) == 0.25
    assert influx.asked == [(START, END)]


async def test_the_recent_average_price_comes_from_the_influx_client_it_holds() -> None:
    influx = FakeInflux(average_price=0.4)
    client = build_client(influx)
    assert await client.avg_price_hours(1, now=lambda: END) == 0.4
    assert influx.asked[0][1] == END


async def test_the_state_of_an_entity_is_read_through_the_state_reader_it_holds() -> None:
    states = FakeStates({"switch.printer": "on"})
    assert await build_client(FakeInflux(), states).get_state("switch.printer") == {"state": "on"}


async def test_the_current_power_and_price_are_read_from_the_sensors_of_the_settings() -> None:
    states = FakeStates({"sensor.power": "112.5", "sensor.price": "0.27"})
    client = build_client(FakeInflux(), states)
    assert await client.get_current_power() == 112.5
    assert await client.get_current_price() == 0.27
    assert states.asked == ["sensor.power", "sensor.price"]


async def test_the_current_price_is_written_to_the_influx_client_it_holds() -> None:
    influx = FakeInflux()
    client = build_client(influx, FakeStates({"sensor.price": "0.31"}))
    await client.record_current_price(now=lambda: END)
    assert influx.written == [(END, 0.31)]
