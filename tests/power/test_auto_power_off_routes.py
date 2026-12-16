import pytest
from httpx import AsyncClient

from app.main import app
from app.power.application.auto_power_off import AutoPowerOff
from app.power.composition import SqliteAutoPowerOffSettingsStore
from app.power.domain.auto_power_off import AutoPowerOffSettings, PrinterActivity
from app.routes.dependencies import provide_auto_power_off
from tests.route_fakes import override_provider

IDLE = PrinterActivity(print_state="standby", heater_temperatures=[22.0], switch_on=True)
STARTED_AT = 1000.0


class IdlePrinter:
    """An idle printer with its power on, and a clock that the test moves."""

    def __init__(self) -> None:
        self.now = STARTED_AT
        self.power_offs = 0

    def clock(self) -> float:
        return self.now

    async def read_activity(self) -> PrinterActivity:
        return IDLE

    async def load_settings(self) -> AutoPowerOffSettings:
        return AutoPowerOffSettings(enabled=True, idle_minutes=30)

    async def power_off(self) -> None:
        self.power_offs += 1


@pytest.fixture
def printer() -> IdlePrinter:
    return IdlePrinter()


@pytest.fixture
def auto_power_off(provider_overrides, printer) -> AutoPowerOff:
    real = AutoPowerOff(printer.read_activity, printer.load_settings, printer.power_off, printer.clock)
    override_provider(provider_overrides, provide_auto_power_off, real)
    return real


async def test_the_settings_and_the_time_of_the_power_off_are_shown(client: AsyncClient, auto_power_off):
    await auto_power_off.check()
    body = (await client.get("/api/control/auto-power-off")).json()
    assert body == {"enabled": True, "idle_minutes": 30, "off_at": STARTED_AT + 30 * 60}


async def test_the_idle_time_and_the_switch_are_changed_and_kept(client: AsyncClient, auto_power_off):
    response = await client.put("/api/control/auto-power-off", json={"idle_minutes": 15, "enabled": False})
    assert response.json()["idle_minutes"] == 15
    body = (await client.get("/api/control/auto-power-off")).json()
    assert (body["idle_minutes"], body["enabled"]) == (15, False)


async def test_an_idle_time_that_makes_no_sense_is_a_422_with_the_reason(client: AsyncClient, auto_power_off):
    response = await client.put("/api/control/auto-power-off", json={"idle_minutes": 0})
    assert response.status_code == 422
    assert "at least 1" in str(response.json())


async def test_postponing_moves_the_time_of_the_power_off_by_the_given_minutes(
    client: AsyncClient, auto_power_off, printer
):
    await auto_power_off.check()
    assert (await client.post("/api/control/auto-power-off/postpone", json={"minutes": 60})).status_code == 200
    await auto_power_off.check()
    body = (await client.get("/api/control/auto-power-off")).json()
    assert body["off_at"] == STARTED_AT + 60 * 60
    printer.now = STARTED_AT + 31 * 60
    await auto_power_off.check()
    assert printer.power_offs == 0


async def test_postponing_for_no_time_or_more_than_a_day_is_a_422(client: AsyncClient, auto_power_off):
    for minutes in (0, 1441):
        response = await client.post("/api/control/auto-power-off/postpone", json={"minutes": minutes})
        assert response.status_code == 422


async def test_canceling_keeps_the_power_on_until_the_printer_has_been_busy(
    client: AsyncClient, auto_power_off, printer
):
    await auto_power_off.check()
    assert (await client.post("/api/control/auto-power-off/cancel")).status_code == 200
    assert (await client.get("/api/control/auto-power-off")).json()["off_at"] is None
    printer.now = STARTED_AT + 31 * 60
    await auto_power_off.check()
    assert printer.power_offs == 0


async def test_an_idle_time_of_more_than_a_day_is_a_422(client: AsyncClient, auto_power_off):
    response = await client.put("/api/control/auto-power-off", json={"idle_minutes": 1441})
    assert response.status_code == 422


def test_the_schema_of_the_change_carries_the_limits_of_the_idle_time():
    schema = app.openapi()["components"]["schemas"]["app__routes__auto_power_off__SettingsChange"]["properties"][
        "idle_minutes"
    ]
    limits = {(option.get("minimum"), option.get("maximum")) for option in schema["anyOf"]}
    assert (1, 1440) in limits


async def test_a_stored_idle_time_that_makes_no_sense_shows_the_defaults(client: AsyncClient, auto_power_off, database):
    await SqliteAutoPowerOffSettingsStore(database).save_values({"idle_minutes": 99999})
    response = await client.get("/api/control/auto-power-off")
    body = response.json()
    assert (response.status_code, body["enabled"], body["idle_minutes"]) == (200, True, 30)
