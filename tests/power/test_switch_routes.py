import json

import httpx
import pytest
from httpx import AsyncClient

from app.power.interface import switch_routes
from app.routes.dependencies import provide_http_client_factory
from tests.route_fakes import (
    FakeHomeAssistant,
    FakePrinterPower,
    install_fakes,
    install_settings,
    override_provider,
    recording_client_factory,
    refusing_client_factory,
)
from tests.settings_fakes import isolated_settings


async def test_the_switches_are_listed_with_their_state_and_unknown_when_unreadable(
    client: AsyncClient, provider_overrides
):
    install_settings(
        provider_overrides, ha_switches="Power strip=switch.strip,Pi=switch.pi", ha_power_switch="switch.plug"
    )
    install_fakes(
        provider_overrides, home_assistant=FakeHomeAssistant(states={"switch.strip": "on", "switch.plug": "off"})
    )
    body = (await client.get("/api/control/switches")).json()
    assert [(item["key"], item["label"], item["entity_id"], item["state"]) for item in body] == [
        ("printer-power", "Printer power", "switch.plug", "off"),
        ("power-strip", "Power strip", "switch.strip", "on"),
        ("pi", "Pi", "switch.pi", "unknown"),
    ]


async def test_an_unknown_switch_is_a_404(client: AsyncClient, provider_overrides):
    install_settings(provider_overrides, ha_switches="")
    for action in ("on", "off"):
        response = await client.post(f"/api/control/switches/none/{action}")
        assert (response.status_code, response.json()["detail"]) == (404, "Switch not found")


@pytest.mark.parametrize("action", ["on", "off"])
async def test_a_switch_that_home_assistant_cannot_reach_is_a_502(client: AsyncClient, provider_overrides, action):
    install_settings(provider_overrides, ha_switches="Pi=switch.pi")
    override_provider(provider_overrides, provide_http_client_factory, refusing_client_factory())
    response = await client.post(f"/api/control/switches/pi/{action}")
    assert (response.status_code, response.json()["detail"]) == (502, "Home Assistant does not answer")


@pytest.mark.parametrize("action", ["on", "off"])
async def test_a_switch_is_turned_on_or_off_through_home_assistant(client: AsyncClient, provider_overrides, action):
    install_settings(provider_overrides, ha_switches="Pi=switch.pi", ha_token="secret-token")
    requests: list[httpx.Request] = []
    override_provider(provider_overrides, provide_http_client_factory, recording_client_factory(requests))
    response = await client.post(f"/api/control/switches/pi/{action}")
    assert response.json()["state"] == action
    request = requests[0]
    assert request.url.path == f"/api/services/homeassistant/turn_{action}"
    assert json.loads(request.content) == {"entity_id": "switch.pi"}
    assert request.headers["authorization"] == "Bearer secret-token"


async def test_the_power_state_is_read_from_home_assistant(client: AsyncClient, provider_overrides):
    install_settings(provider_overrides, ha_power_switch="switch.plug")
    requests: list[httpx.Request] = []
    override_provider(provider_overrides, provide_http_client_factory, recording_client_factory(requests, state="off"))
    response = await client.get("/api/control/power")
    assert response.json() == {"state": "off"}
    assert requests[0].url.path == "/api/states/switch.plug"


@pytest.mark.parametrize("action", ["on", "off"])
async def test_the_printer_power_is_switched_through_home_assistant(client: AsyncClient, provider_overrides, action):
    install_settings(provider_overrides, ha_power_switch="switch.plug")
    requests: list[httpx.Request] = []
    override_provider(provider_overrides, provide_http_client_factory, recording_client_factory(requests))
    response = await client.post(f"/api/control/power/{action}")
    assert response.json()["state"] == action
    assert requests[-1].url.path == f"/api/services/homeassistant/turn_{action}"


@pytest.mark.parametrize(("method", "path"), [("get", "power"), ("post", "power/on"), ("post", "power/off")])
async def test_the_power_switch_is_a_502_when_home_assistant_cannot_be_reached(
    client: AsyncClient, provider_overrides, method, path
):
    install_settings(provider_overrides)
    override_provider(provider_overrides, provide_http_client_factory, refusing_client_factory())
    response = await getattr(client, method)(f"/api/control/{path}")
    assert (response.status_code, response.json()["detail"]) == (502, "Home Assistant does not answer")


async def test_switching_the_printer_off_tells_the_power_so_the_power_off_is_expected(
    client: AsyncClient, provider_overrides, printer_power
):
    install_settings(provider_overrides, ha_power_switch="switch.plug")
    override_provider(provider_overrides, provide_http_client_factory, recording_client_factory([]))
    await client.post("/api/control/power/off")
    assert printer_power.calls == ["note_power_cut"]


async def test_switching_another_switch_leaves_the_printer_power_alone(
    client: AsyncClient, provider_overrides, printer_power
):
    install_settings(provider_overrides, ha_switches="Pi=switch.pi")
    override_provider(provider_overrides, provide_http_client_factory, recording_client_factory([]))
    await client.post("/api/control/switches/pi/off")
    await client.post("/api/control/switches/pi/on")
    assert printer_power.calls == []


async def test_a_power_off_that_home_assistant_refuses_is_not_noted(
    client: AsyncClient, provider_overrides, printer_power
):
    install_settings(provider_overrides)
    override_provider(provider_overrides, provide_http_client_factory, refusing_client_factory())
    assert (await client.post("/api/control/power/off")).status_code == 502
    assert printer_power.calls == []


async def test_the_power_switch_is_the_configured_one() -> None:
    requests: list[httpx.Request] = []
    app_settings = isolated_settings(ha_power_switch="switch.plug")
    create_client = recording_client_factory(requests)
    await switch_routes.power_on(create_client, FakeHomeAssistant(), app_settings)
    await switch_routes.power_off(create_client, FakeHomeAssistant(), FakePrinterPower(), app_settings)
    assert [(request.url.path, json.loads(request.content)) for request in requests] == [
        ("/api/services/homeassistant/turn_on", {"entity_id": "switch.plug"}),
        ("/api/services/homeassistant/turn_off", {"entity_id": "switch.plug"}),
    ]
