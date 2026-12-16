import httpx
import pytest
from httpx import AsyncClient

from app.routes.dependencies import provide_http_client_factory
from tests.route_fakes import (
    FakeHomeAssistant,
    FakeMoonraker,
    install_fakes,
    install_settings,
    override_provider,
    recording_client_factory,
)

COMMANDS = [
    ("/api/control/restart", "/printer/restart"),
    ("/api/control/firmware_restart", "/printer/firmware_restart"),
    ("/api/control/emergency_stop", "/printer/emergency_stop"),
    ("/api/control/pause", "/printer/print/pause"),
    ("/api/control/resume", "/printer/print/resume"),
    ("/api/control/cancel", "/printer/print/cancel"),
]


@pytest.mark.parametrize(("route", "printer_path"), COMMANDS)
async def test_a_command_is_posted_to_the_printer(client: AsyncClient, provider_overrides, route, printer_path):
    moonraker = FakeMoonraker()
    install_fakes(provider_overrides, moonraker=moonraker)
    response = await client.post(route)
    assert (response.status_code, response.json()) == (200, {"ok": True})
    assert moonraker.posted == [(printer_path, {})]


@pytest.mark.parametrize(("route", "printer_path"), COMMANDS)
async def test_a_command_the_printer_refuses_is_a_502(client: AsyncClient, provider_overrides, route, printer_path):
    moonraker = FakeMoonraker()
    moonraker.failure = RuntimeError("klipper is not ready")
    install_fakes(provider_overrides, moonraker=moonraker)
    response = await client.post(route)
    assert (response.status_code, response.json()["detail"]) == (502, "klipper is not ready")


async def test_a_print_is_started_with_its_file_name(client: AsyncClient, provider_overrides):
    moonraker = FakeMoonraker()
    install_fakes(provider_overrides, moonraker=moonraker)
    response = await client.post("/api/control/print", params={"filename": "part.gcode"})
    assert response.json() == {"ok": True, "filename": "part.gcode"}
    assert moonraker.posted == [("/printer/print/start", {"filename": "part.gcode"})]


async def test_starting_a_print_the_printer_refuses_is_a_502(client: AsyncClient, provider_overrides):
    moonraker = FakeMoonraker()
    moonraker.failure = RuntimeError("busy")
    install_fakes(provider_overrides, moonraker=moonraker)
    assert (await client.post("/api/control/print", params={"filename": "a.gcode"})).status_code == 502


async def start_print_with_the_printer_switch(
    client, provider_overrides, printer_power, switch_state: str, ready: bool = True
):
    install_settings(provider_overrides, ha_power_switch="switch.plug", ha_switches="")
    requests: list[httpx.Request] = []
    moonraker = FakeMoonraker()
    printer_power.ready = ready
    install_fakes(
        provider_overrides, moonraker=moonraker, home_assistant=FakeHomeAssistant(states={"switch.plug": switch_state})
    )
    override_provider(provider_overrides, provide_http_client_factory, recording_client_factory(requests))
    response = await client.post("/api/control/print", params={"filename": "part.gcode"})
    return response, requests, moonraker


async def test_a_print_started_while_the_printer_is_off_switches_the_power_on_and_waits_for_klipper(
    client: AsyncClient, provider_overrides, printer_power
):
    response, requests, moonraker = await start_print_with_the_printer_switch(
        client, provider_overrides, printer_power, "off"
    )
    assert response.status_code == 200
    assert [request.url.path for request in requests] == ["/api/services/homeassistant/turn_on"]
    assert printer_power.calls == ["wait_until_ready"]
    assert moonraker.posted == [("/printer/print/start", {"filename": "part.gcode"})]


async def test_a_print_is_not_started_when_klipper_does_not_get_ready_after_the_power_came_on(
    client: AsyncClient, provider_overrides, printer_power
):
    response, _, moonraker = await start_print_with_the_printer_switch(
        client, provider_overrides, printer_power, "off", ready=False
    )
    assert response.status_code == 502
    assert "did not get ready" in response.json()["detail"]
    assert moonraker.posted == []


async def test_a_print_started_while_the_printer_is_on_does_not_touch_the_power(
    client: AsyncClient, provider_overrides, printer_power
):
    response, requests, moonraker = await start_print_with_the_printer_switch(
        client, provider_overrides, printer_power, "on"
    )
    assert response.status_code == 200
    assert requests == []
    assert printer_power.calls == []
    assert len(moonraker.posted) == 1


@pytest.mark.parametrize("route", ["/api/control/restart", "/api/control/firmware_restart"])
async def test_a_restart_that_hoard_starts_is_noted_as_expected(
    client: AsyncClient, provider_overrides, printer_power, route
):
    install_fakes(provider_overrides, moonraker=FakeMoonraker())
    await client.post(route)
    assert printer_power.calls == ["note_expected_restart"]


@pytest.mark.parametrize("route", ["/api/control/restart", "/api/control/firmware_restart"])
async def test_a_restart_the_printer_refuses_is_not_noted(
    client: AsyncClient, provider_overrides, printer_power, route
):
    moonraker = FakeMoonraker()
    moonraker.failure = RuntimeError("klipper is not ready")
    install_fakes(provider_overrides, moonraker=moonraker)
    await client.post(route)
    assert printer_power.calls == []
