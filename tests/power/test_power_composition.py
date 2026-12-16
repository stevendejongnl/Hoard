import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.bootstrap.settings import Settings
from app.db import Database
from app.power.application.auto_power_off import watch_auto_power_off
from app.power.application.auto_power_off_settings import AutoPowerOffSettingsService
from app.power.composition import SqliteAutoPowerOffSettingsStore, build_auto_power_off
from tests.database_registry import create_initialised_database
from tests.route_fakes import FakePrinterPower, recording_client_factory
from tests.settings_fakes import isolated_settings

PRINTER_ONLY = isolated_settings(ha_power_switch="switch.plug", ha_switches="", ha_url="http://ha.test", ha_token="t")
PRINTER_ON_A_PI = isolated_settings(
    ha_power_switch="switch.plug",
    ha_switches='[{"label": "Pi", "entity": "switch.pi"}, {"label": "Printer power", "printer": true, "requires": "Pi"}]',
    ha_url="http://ha.test",
    ha_token="t",
)


class FakeHub:
    def __init__(self, printer_state: dict[str, Any], power: dict[str, Any]) -> None:
        self.values = {"printer_state": printer_state, "power": power}

    def last_value(self, event: str) -> dict[str, Any]:
        return self.values.get(event, {})


class FakeKlipper:
    async def get(self, path: str, **params: Any) -> Any:
        return {"status": {"extruder": {"temperature": 25.0}, "heater_bed": {"temperature": 24.0}}}


class FakeClock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
async def database(tmp_path: Path) -> Database:
    database = await create_initialised_database(str(tmp_path / "hoard.db"))
    return database


def make_auto_power_off(database: Database, app_settings: Settings, requests: list[httpx.Request], power=None):
    clock = FakeClock()
    hub = FakeHub({"state": "standby"}, {"switch": "on"})
    factory = recording_client_factory(requests)
    settings_service = AutoPowerOffSettingsService(SqliteAutoPowerOffSettingsStore(database))
    auto = build_auto_power_off(
        settings_service, FakeKlipper(), power or FakePrinterPower(), hub, app_settings, factory, clock
    )
    return auto, clock


async def test_an_idle_printer_is_switched_off_through_home_assistant_and_the_power_cut_is_noted(database: Database):
    requests: list[httpx.Request] = []
    power = FakePrinterPower()
    auto, clock = make_auto_power_off(database, PRINTER_ONLY, requests, power)
    await auto.check()
    clock.now = 31 * 60
    await auto.check()
    assert power.calls == ["note_power_cut"]
    assert requests[0].url.path == "/api/services/homeassistant/turn_off"
    assert json.loads(requests[0].content) == {"entity_id": "switch.plug"}


async def test_only_the_printer_switch_is_cut_and_not_what_it_needs(database: Database):
    requests: list[httpx.Request] = []
    auto, clock = make_auto_power_off(database, PRINTER_ON_A_PI, requests)
    await auto.check()
    clock.now = 31 * 60
    await auto.check()
    assert [json.loads(request.content)["entity_id"] for request in requests] == ["switch.plug"]


async def test_the_stored_settings_decide_when_the_power_goes_off(database: Database):
    await SqliteAutoPowerOffSettingsStore(database).save_values({"idle_minutes": 5})
    requests: list[httpx.Request] = []
    auto, clock = make_auto_power_off(database, PRINTER_ONLY, requests)
    await auto.check()
    clock.now = 5 * 60
    await auto.check()
    assert len(requests) == 1


class StopTestError(Exception):
    """Raised by the fake sleep to end the loop."""


async def test_the_watcher_checks_every_round_and_goes_on_after_an_error():
    checks = 0

    class FlakyAutoPowerOff:
        async def check(self) -> None:
            nonlocal checks
            checks += 1
            if checks == 1:
                raise ConnectionError("moonraker is down")

    slept: list[float] = []

    async def sleep(seconds: float) -> None:
        slept.append(seconds)
        if len(slept) == 2:
            raise StopTestError

    with pytest.raises(StopTestError):
        await watch_auto_power_off(FlakyAutoPowerOff(), sleep, interval=9)
    assert (checks, slept) == (2, [9, 9])


async def test_a_refused_turn_off_does_not_open_the_grace_window_of_a_power_cut(database: Database):
    refusing_factory = lambda **options: httpx.AsyncClient(  # noqa: E731
        transport=httpx.MockTransport(lambda request: httpx.Response(500)), **options
    )
    power = FakePrinterPower()
    hub = FakeHub({"state": "standby"}, {"switch": "on"})
    clock = FakeClock()
    settings_service = AutoPowerOffSettingsService(SqliteAutoPowerOffSettingsStore(database))
    auto = build_auto_power_off(settings_service, FakeKlipper(), power, hub, PRINTER_ONLY, refusing_factory, clock)
    await auto.check()
    clock.now = 31 * 60
    with pytest.raises(httpx.HTTPStatusError):
        await auto.check()
    assert power.calls == []
