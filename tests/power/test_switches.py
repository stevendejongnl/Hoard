import json

import httpx

from app.power.domain.switches import (
    SwitchDefinition,
    create_switch_key,
    find_dependents,
    parse_switch_definitions,
    read_switch_definitions,
)
from app.routes.dependencies import provide_http_client_factory
from tests.route_fakes import (
    FakeHomeAssistant,
    install_fakes,
    install_settings,
    override_provider,
    recording_client_factory,
)
from tests.settings_fakes import isolated_settings

POWER_STRIP = "Power strip=switch.feed_plug"
PI = "Raspberry Pi=switch.pi_outlet"
PRINTER_DESCRIPTION = "Powers the printer's boards: Klipper cannot connect to the MCU while it is off"
DRYER = "Filament dryer=switch.dryer_outlet"


def configure(provider_overrides, text: str, **values: str) -> None:
    install_settings(provider_overrides, ha_switches=text, **values)


def test_no_extra_switches_are_configured_by_default() -> None:
    assert isolated_settings().ha_switches == ""


def test_a_key_is_the_label_in_lowercase_words_joined_by_dashes() -> None:
    assert create_switch_key("Raspberry Pi") == "raspberry-pi"
    assert create_switch_key("  Filament dryer (attic) ") == "filament-dryer-attic"


def test_the_definitions_come_from_label_and_entity_pairs() -> None:
    definitions = parse_switch_definitions(f"{POWER_STRIP},{PI}")
    assert definitions == [
        SwitchDefinition(key="power-strip", label="Power strip", entity_id="switch.feed_plug"),
        SwitchDefinition(key="raspberry-pi", label="Raspberry Pi", entity_id="switch.pi_outlet"),
    ]


def test_spaces_around_the_pairs_are_ignored() -> None:
    definitions = parse_switch_definitions("  Pi = switch.pi_outlet , Dryer = switch.dryer_outlet  ")
    assert [definition.entity_id for definition in definitions] == ["switch.pi_outlet", "switch.dryer_outlet"]


def test_a_pair_without_a_label_or_an_entity_is_skipped() -> None:
    definitions = parse_switch_definitions("=switch.a,Label=,no equals sign,Pi=switch.pi_outlet")
    assert [definition.label for definition in definitions] == ["Pi"]


def test_two_switches_with_the_same_label_get_different_keys() -> None:
    definitions = parse_switch_definitions("Lamp=switch.one,Lamp=switch.two")
    assert [definition.key for definition in definitions] == ["lamp", "lamp-2"]


def test_an_empty_setting_gives_no_definitions() -> None:
    assert parse_switch_definitions("") == []


async def test_the_list_shows_every_switch_with_its_state(client, provider_overrides) -> None:
    states = {"switch.feed_plug": "on", "switch.pi_outlet": "off", "switch.machine_outlet": "on"}
    configure(provider_overrides, f"{POWER_STRIP},{PI}", ha_power_switch="switch.machine_outlet")
    install_fakes(provider_overrides, home_assistant=FakeHomeAssistant(states=states))
    response = await client.get("/api/control/switches")
    assert response.status_code == 200
    assert response.json() == [
        {
            "key": "printer-power",
            "label": "Printer power",
            "entity_id": "switch.machine_outlet",
            "state": "on",
            "requires": None,
            "is_printer": True,
            "description": PRINTER_DESCRIPTION,
        },
        {
            "key": "power-strip",
            "label": "Power strip",
            "entity_id": "switch.feed_plug",
            "state": "on",
            "requires": None,
            "is_printer": False,
            "description": "",
        },
        {
            "key": "raspberry-pi",
            "label": "Raspberry Pi",
            "entity_id": "switch.pi_outlet",
            "state": "off",
            "requires": None,
            "is_printer": False,
            "description": "",
        },
    ]


async def test_a_switch_that_home_assistant_cannot_read_is_unknown(client, provider_overrides) -> None:
    configure(provider_overrides, PI)
    install_fakes(provider_overrides, home_assistant=FakeHomeAssistant(states={}))
    response = await client.get("/api/control/switches")
    assert [item["state"] for item in response.json()] == ["unknown", "unknown"]


async def test_the_list_has_only_the_printer_power_without_configured_switches(client, provider_overrides) -> None:
    configure(provider_overrides, "")
    assert [item["key"] for item in (await client.get("/api/control/switches")).json()] == ["printer-power"]


async def test_a_switch_is_turned_on_and_off_through_home_assistant(client, provider_overrides) -> None:
    requests: list[httpx.Request] = []
    configure(provider_overrides, f"{PI},{DRYER}")
    override_provider(provider_overrides, provide_http_client_factory, recording_client_factory(requests))
    assert (await client.post("/api/control/switches/filament-dryer/on")).json() == {"state": "on"}
    assert (await client.post("/api/control/switches/raspberry-pi/off")).json()["state"] == "off"
    assert [(request.url.path, json.loads(request.content)["entity_id"]) for request in requests] == [
        ("/api/services/homeassistant/turn_on", "switch.dryer_outlet"),
        ("/api/services/homeassistant/turn_off", "switch.pi_outlet"),
    ]


async def test_an_unknown_switch_is_not_found(client, provider_overrides) -> None:
    configure(provider_overrides, PI)
    assert (await client.post("/api/control/switches/nothing/on")).status_code == 404


async def test_a_failing_home_assistant_is_a_bad_gateway(client, provider_overrides) -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline")

    configure(provider_overrides, PI)
    override_provider(
        provider_overrides,
        provide_http_client_factory,
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(refuse)),
    )
    assert (await client.post("/api/control/switches/raspberry-pi/on")).status_code == 502


PRINTER_ENTITY = "switch.machine_outlet"


def test_the_printer_power_says_that_klipper_needs_it_for_the_mcu_unless_the_config_says_otherwise() -> None:
    definitions = read_switch_definitions("", PRINTER_ENTITY)
    assert definitions[0].description == PRINTER_DESCRIPTION
    text = json.dumps([{"label": "Printer", "printer": True, "description": "Printer outlet, behind the Pi"}])
    assert read_switch_definitions(text, PRINTER_ENTITY)[0].description == "Printer outlet, behind the Pi"


def test_a_switch_has_the_description_of_the_config_and_none_without_one() -> None:
    text = json.dumps(
        [
            {"label": "Pi", "entity": "switch.pi", "description": "The host of Klipper and Moonraker"},
            {"label": "Dryer", "entity": "switch.dryer"},
        ]
    )
    definitions = read_switch_definitions(text, PRINTER_ENTITY)
    assert [(item.label, item.description) for item in definitions] == [
        ("Printer power", PRINTER_DESCRIPTION),
        ("Pi", "The host of Klipper and Moonraker"),
        ("Dryer", ""),
    ]


def test_a_switch_says_how_to_know_it_is_ready_how_to_shut_it_down_and_how_long_to_wait() -> None:
    text = json.dumps(
        [
            {"label": "Pi", "entity": "switch.pi", "ready": "moonraker", "shutdown": "host", "timeout": 240},
            {"label": "Printer", "printer": True, "requires": "Pi", "ready": "klipper"},
        ]
    )
    definitions = read_switch_definitions(text, PRINTER_ENTITY)
    assert [(item.ready, item.shutdown, item.timeout_seconds) for item in definitions] == [
        ("moonraker", "host", 240),
        ("klipper", "", 180),
    ]


def test_a_boolean_timeout_is_ignored() -> None:
    text = json.dumps([{"label": "Pi", "entity": "switch.pi", "timeout": True}])
    pi = next(item for item in read_switch_definitions(text, PRINTER_ENTITY) if item.label == "Pi")
    assert pi.timeout_seconds == 180


def test_an_unknown_readiness_shutdown_or_timeout_is_ignored() -> None:
    text = json.dumps([{"label": "Pi", "entity": "switch.pi", "ready": "ping", "shutdown": "yes", "timeout": "soon"}])
    pi = read_switch_definitions(text, PRINTER_ENTITY)[1]
    assert (pi.ready, pi.shutdown, pi.timeout_seconds) == ("", "", 180)


def read_pairs(entries: list[dict], printer_entity_id: str = PRINTER_ENTITY) -> list[SwitchDefinition]:
    return read_switch_definitions(json.dumps(entries), printer_entity_id)


def test_json_that_does_not_parse_or_is_not_a_list_leaves_only_the_printer_power() -> None:
    for text in ("[not json", "[]", '{"label": "Pi"}'):
        assert [item.key for item in read_switch_definitions(text, PRINTER_ENTITY)] == ["printer-power"]
    object_text = '[{"label": "Pi"}]'
    assert [item.key for item in read_switch_definitions(object_text, PRINTER_ENTITY)] == ["printer-power"]


def test_a_json_item_without_a_label_an_entity_or_an_object_is_skipped() -> None:
    entries = [
        "text",
        {"entity": "switch.nolabel"},
        {"label": "No entity"},
        {"label": "Pi", "entity": "switch.pi"},
    ]
    assert [item.label for item in read_pairs(entries)] == ["Printer power", "Pi"]


def test_a_printer_entry_takes_the_entity_of_the_setting_and_keeps_its_place() -> None:
    entries = [{"label": "Pi", "entity": "switch.pi"}, {"label": "Printer", "printer": True}]
    definitions = read_pairs(entries)
    assert [(item.label, item.is_printer, item.entity_id) for item in definitions] == [
        ("Pi", False, "switch.pi"),
        ("Printer", True, PRINTER_ENTITY),
    ]


def test_a_switch_that_requires_another_gets_the_key_of_that_other() -> None:
    entries = [{"label": "Pi", "entity": "switch.pi"}, {"label": "Dryer", "entity": "switch.dryer", "requires": "Pi"}]
    requires = {item.label: item.requires for item in read_pairs(entries)}
    assert requires == {"Printer power": None, "Pi": None, "Dryer": "pi"}


def test_a_switch_that_requires_an_unknown_label_requires_nothing() -> None:
    entries = [{"label": "Dryer", "entity": "switch.dryer", "requires": "Ghost"}]
    assert read_pairs(entries)[1].requires is None


def test_switches_that_need_each_other_in_a_circle_are_cut_open_at_the_first() -> None:
    entries = [
        {"label": "A", "entity": "switch.a", "requires": "B"},
        {"label": "B", "entity": "switch.b", "requires": "A"},
        {"label": "C", "entity": "switch.c", "requires": "A"},
    ]
    requires = {item.label: item.requires for item in read_pairs(entries)}
    assert requires == {"Printer power": None, "A": None, "B": "a", "C": "a"}


def test_the_dependents_of_a_switch_come_deepest_first() -> None:
    entries = [
        {"label": "Pi", "entity": "switch.pi"},
        {"label": "Printer", "printer": True, "requires": "Pi"},
        {"label": "Light", "entity": "switch.light", "requires": "Printer"},
    ]
    definitions = read_pairs(entries)
    assert [item.label for item in find_dependents(definitions, "pi")] == ["Light", "Printer"]
    assert find_dependents(definitions, "light") == []
