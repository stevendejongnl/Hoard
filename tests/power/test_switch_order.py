import json

import httpx
from httpx import AsyncClient

from app.power.domain.switches import PRINTER_POWER_DESCRIPTION, SwitchDefinition, read_switch_definitions
from app.routes.dependencies import provide_http_client_factory
from tests.route_fakes import (
    FakeHomeAssistant,
    install_fakes,
    install_settings,
    override_provider,
    recording_client_factory,
)

PRINTER_ENTITY = "switch.machine_outlet"
STRIP = {"label": "Power strip", "entity": "switch.feed_plug"}
PI = {"label": "Raspberry Pi", "entity": "switch.pi_outlet", "requires": "Power strip"}
PRINTER = {"label": "Printer", "printer": True, "requires": "Raspberry Pi"}
DRYER = {"label": "Filament dryer", "entity": "switch.dryer_outlet", "requires": "Power strip"}


def as_json(*entries: dict) -> str:
    return json.dumps(list(entries))


def configure(provider_overrides, *entries: dict) -> None:
    install_settings(provider_overrides, ha_switches=as_json(*entries), ha_power_switch=PRINTER_ENTITY)


def test_a_json_list_keeps_its_order_and_names_what_each_switch_needs() -> None:
    definitions = read_switch_definitions(as_json(STRIP, PI, PRINTER, DRYER), PRINTER_ENTITY)
    assert definitions == [
        SwitchDefinition(key="power-strip", label="Power strip", entity_id="switch.feed_plug"),
        SwitchDefinition(
            key="raspberry-pi", label="Raspberry Pi", entity_id="switch.pi_outlet", requires="power-strip"
        ),
        SwitchDefinition(
            key="printer",
            label="Printer",
            entity_id=PRINTER_ENTITY,
            requires="raspberry-pi",
            is_printer=True,
            description=PRINTER_POWER_DESCRIPTION,
        ),
        SwitchDefinition(
            key="filament-dryer", label="Filament dryer", entity_id="switch.dryer_outlet", requires="power-strip"
        ),
    ]


def test_a_switch_may_need_one_that_comes_later_in_the_list() -> None:
    definitions = read_switch_definitions(as_json(PI, STRIP), PRINTER_ENTITY)
    assert definitions[1].requires == "power-strip"


def test_the_printer_power_comes_first_when_the_list_does_not_place_it() -> None:
    definitions = read_switch_definitions(as_json(STRIP), PRINTER_ENTITY)
    assert [(item.label, item.entity_id, item.is_printer) for item in definitions] == [
        ("Printer power", PRINTER_ENTITY, True),
        ("Power strip", "switch.feed_plug", False),
    ]


def test_the_old_label_and_entity_pairs_still_work_with_the_printer_power_first() -> None:
    definitions = read_switch_definitions("Power strip=switch.feed_plug,Pi=switch.pi_outlet", PRINTER_ENTITY)
    assert [item.key for item in definitions] == ["printer-power", "power-strip", "pi"]
    assert all(item.requires is None for item in definitions)


def test_nothing_configured_still_gives_the_printer_power() -> None:
    assert [item.key for item in read_switch_definitions("", PRINTER_ENTITY)] == ["printer-power"]


def test_a_switch_that_needs_an_unknown_label_needs_nothing() -> None:
    definitions = read_switch_definitions(as_json({**PI, "requires": "Nothing"}), PRINTER_ENTITY)
    assert definitions[1].requires is None


def test_switches_that_need_each_other_in_a_circle_do_not_keep_the_circle() -> None:
    first = {"label": "A", "entity": "switch.a", "requires": "B"}
    second = {"label": "B", "entity": "switch.b", "requires": "A"}
    definitions = read_switch_definitions(as_json(first, second), PRINTER_ENTITY)
    assert [item.requires for item in definitions] == [None, None, "a"]


def test_entries_without_a_label_or_an_entity_are_skipped() -> None:
    entries = as_json({"label": "No entity"}, {"entity": "switch.no_label"}, "text", STRIP)
    assert [item.key for item in read_switch_definitions(entries, PRINTER_ENTITY)] == ["printer-power", "power-strip"]


def test_a_list_that_is_not_valid_json_gives_only_the_printer_power() -> None:
    assert [item.key for item in read_switch_definitions("[{", PRINTER_ENTITY)] == ["printer-power"]


async def test_the_list_says_what_each_switch_needs_and_which_one_is_the_printer(
    client: AsyncClient, provider_overrides
):
    configure(provider_overrides, STRIP, PI, PRINTER)
    states = {"switch.feed_plug": "on", "switch.pi_outlet": "off", PRINTER_ENTITY: "off"}
    install_fakes(provider_overrides, home_assistant=FakeHomeAssistant(states=states))
    body = (await client.get("/api/control/switches")).json()
    assert [(item["key"], item["state"], item["requires"], item["is_printer"]) for item in body] == [
        ("power-strip", "on", None, False),
        ("raspberry-pi", "off", "power-strip", False),
        ("printer", "off", "raspberry-pi", True),
    ]


async def test_a_switch_whose_needed_switch_is_off_is_not_switched_on(client: AsyncClient, provider_overrides):
    configure(provider_overrides, STRIP, PI)
    requests: list[httpx.Request] = []
    install_fakes(provider_overrides, home_assistant=FakeHomeAssistant(states={"switch.feed_plug": "off"}))
    override_provider(provider_overrides, provide_http_client_factory, recording_client_factory(requests))
    response = await client.post("/api/control/switches/raspberry-pi/on")
    assert (response.status_code, response.json()["detail"]) == (409, "Needs Power strip")
    assert requests == []


async def test_a_switch_whose_needed_switch_cannot_be_read_is_not_switched_on(client: AsyncClient, provider_overrides):
    configure(provider_overrides, STRIP, PI)
    install_fakes(provider_overrides, home_assistant=FakeHomeAssistant(states={}))
    assert (await client.post("/api/control/switches/raspberry-pi/on")).status_code == 409


async def test_a_switch_whose_needed_switch_is_on_is_switched_on(client: AsyncClient, provider_overrides):
    configure(provider_overrides, STRIP, PI)
    requests: list[httpx.Request] = []
    install_fakes(provider_overrides, home_assistant=FakeHomeAssistant(states={"switch.feed_plug": "on"}))
    override_provider(provider_overrides, provide_http_client_factory, recording_client_factory(requests))
    response = await client.post("/api/control/switches/raspberry-pi/on")
    assert response.json() == {"state": "on"}
    assert [json.loads(request.content)["entity_id"] for request in requests] == ["switch.pi_outlet"]


async def test_the_printer_power_is_not_switched_on_while_the_pi_is_off(client: AsyncClient, provider_overrides):
    configure(provider_overrides, STRIP, PI, PRINTER)
    install_fakes(provider_overrides, home_assistant=FakeHomeAssistant(states={"switch.pi_outlet": "off"}))
    for path in ("/api/control/power/on", "/api/control/switches/printer/on"):
        response = await client.post(path)
        assert (response.status_code, response.json()["detail"]) == (409, "Needs Raspberry Pi")


def refusing_client_factory(requests: list[httpx.Request], refused_entity: str):
    """Records every request and fails the one that switches the refused entity."""

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if json.loads(request.content)["entity_id"] == refused_entity:
            return httpx.Response(500)
        return httpx.Response(200, json=[])

    return lambda **options: httpx.AsyncClient(transport=httpx.MockTransport(respond), **options)


def switched_entities(requests: list[httpx.Request]) -> list[tuple[str, str]]:
    return [(request.url.path.rsplit("/", 1)[-1], json.loads(request.content)["entity_id"]) for request in requests]


ALL_ON = {"switch.feed_plug": "on", "switch.pi_outlet": "on", PRINTER_ENTITY: "on", "switch.dryer_outlet": "off"}


async def test_switching_off_first_switches_off_what_needs_it_deepest_first(client: AsyncClient, provider_overrides):
    configure(provider_overrides, STRIP, PI, PRINTER, DRYER)
    requests: list[httpx.Request] = []
    install_fakes(provider_overrides, home_assistant=FakeHomeAssistant(states=ALL_ON))
    override_provider(provider_overrides, provide_http_client_factory, recording_client_factory(requests))
    response = await client.post("/api/control/switches/power-strip/off")
    assert response.json() == {"state": "off", "also_off": ["printer", "raspberry-pi"]}
    assert switched_entities(requests) == [
        ("turn_off", PRINTER_ENTITY),
        ("turn_off", "switch.pi_outlet"),
        ("turn_off", "switch.feed_plug"),
    ]


async def test_a_switch_that_nothing_needs_is_switched_off_alone(client: AsyncClient, provider_overrides):
    configure(provider_overrides, STRIP, PI, PRINTER, DRYER)
    requests: list[httpx.Request] = []
    install_fakes(provider_overrides, home_assistant=FakeHomeAssistant(states=ALL_ON))
    override_provider(provider_overrides, provide_http_client_factory, recording_client_factory(requests))
    assert (await client.post("/api/control/power/off")).json() == {"state": "off", "also_off": []}
    assert switched_entities(requests) == [("turn_off", PRINTER_ENTITY)]


async def test_the_switch_stays_on_when_one_that_needs_it_does_not_switch_off(client: AsyncClient, provider_overrides):
    configure(provider_overrides, STRIP, PI, PRINTER, DRYER)
    requests: list[httpx.Request] = []
    install_fakes(provider_overrides, home_assistant=FakeHomeAssistant(states=ALL_ON))
    override_provider(
        provider_overrides, provide_http_client_factory, refusing_client_factory(requests, PRINTER_ENTITY)
    )
    response = await client.post("/api/control/switches/power-strip/off")
    assert response.status_code == 502
    assert switched_entities(requests) == [("turn_off", PRINTER_ENTITY)]


def failing_for_entity(entity_id: str, requests: list[httpx.Request]):
    """A factory of HTTP clients that answer 500 to the service calls for one entity and 200 to the rest."""

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        failed = json.loads(request.content)["entity_id"] == entity_id
        return httpx.Response(500 if failed else 200, json={})

    return lambda **options: httpx.AsyncClient(transport=httpx.MockTransport(respond), **options)


async def test_the_power_cut_is_noted_when_the_printer_went_off_before_a_later_switch_failed(
    client: AsyncClient, provider_overrides, printer_power
):
    configure(provider_overrides, STRIP, PI, PRINTER)
    install_fakes(
        provider_overrides,
        home_assistant=FakeHomeAssistant(
            states={"switch.feed_plug": "on", "switch.pi_outlet": "on", PRINTER_ENTITY: "on"}
        ),
    )
    requests: list[httpx.Request] = []
    override_provider(provider_overrides, provide_http_client_factory, failing_for_entity("switch.pi_outlet", requests))
    response = await client.post("/api/control/switches/power-strip/off")
    assert response.status_code == 502
    assert PRINTER_ENTITY in [json.loads(request.content)["entity_id"] for request in requests]
    assert printer_power.calls == ["note_power_cut"]
