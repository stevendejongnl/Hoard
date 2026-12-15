from datetime import UTC, datetime

from app.routes.dependencies import provide_now
from tests.route_fakes import FakeHomeAssistant, FakeMoonraker, install_fakes, override_provider

NOW = datetime(2026, 12, 1, 15, 0, tzinfo=UTC)
MIDNIGHT = "2026-11-30T23:00:00+00:00"
PRINT_PATH = "/printer/objects/query"


class WindowedHomeAssistant(FakeHomeAssistant):
    def __init__(self, **values) -> None:
        super().__init__(**values)
        self.windows: list[tuple[datetime, datetime]] = []

    async def energy_used_kwh(self, start: datetime, end: datetime) -> float | None:
        self.windows.append((start, end))
        return self.energy_kwh


def printing(state: str, seconds: float) -> FakeMoonraker:
    return FakeMoonraker({PRINT_PATH: {"status": {"print_stats": {"state": state, "total_duration": seconds}}}})


async def read_energy(client, provider_overrides, home_assistant, moonraker) -> dict:
    install_fakes(provider_overrides, home_assistant=home_assistant, moonraker=moonraker)
    override_provider(provider_overrides, provide_now, NOW)
    return (await client.get("/api/control/energy", params={"since": MIDNIGHT})).json()


async def test_the_energy_since_midnight_and_its_price(client, provider_overrides):
    home_assistant = WindowedHomeAssistant(energy_kwh=0.42, average_price=0.16)
    energy = await read_energy(client, provider_overrides, home_assistant, printing("standby", 0))
    assert energy == {"today": {"kwh": 0.42, "eur": 0.07}, "print": None}
    assert home_assistant.windows == [(datetime.fromisoformat(MIDNIGHT), NOW)]


async def test_a_running_print_has_the_energy_since_it_started(client, provider_overrides):
    home_assistant = WindowedHomeAssistant(energy_kwh=0.31, average_price=0.16)
    energy = await read_energy(client, provider_overrides, home_assistant, printing("printing", 3600))
    assert energy["print"] == {"kwh": 0.31, "eur": 0.05}
    assert home_assistant.windows[-1] == (datetime(2026, 12, 1, 14, 0, tzinfo=UTC), NOW)


async def test_without_statistics_there_is_no_figure(client, provider_overrides):
    moonraker = FakeMoonraker({PRINT_PATH: ConnectionError("off")})
    energy = await read_energy(client, provider_overrides, WindowedHomeAssistant(), moonraker)
    assert energy == {"today": None, "print": None}


async def test_a_start_without_a_time_zone_is_refused(client, provider_overrides):
    install_fakes(provider_overrides, home_assistant=FakeHomeAssistant(), moonraker=FakeMoonraker())
    response = await client.get("/api/control/energy", params={"since": "2026-12-01T00:00:00"})
    assert response.status_code == 422


class BrokenHomeAssistant(FakeHomeAssistant):
    async def energy_used_kwh(self, start: datetime, end: datetime) -> float | None:
        raise ConnectionError("Home Assistant is down")


async def test_an_energy_figure_that_cannot_be_read_is_logged(client, provider_overrides, caplog):
    energy = await read_energy(client, provider_overrides, BrokenHomeAssistant(), printing("standby", 0))
    assert energy == {"today": None, "print": None}
    assert "Home Assistant is down" in caplog.text


async def test_a_print_start_that_cannot_be_read_is_logged(client, provider_overrides, caplog):
    moonraker = FakeMoonraker({PRINT_PATH: ConnectionError("printer is off")})
    await read_energy(client, provider_overrides, WindowedHomeAssistant(), moonraker)
    assert "printer is off" in caplog.text
