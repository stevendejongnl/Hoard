import pytest

from app.main import app
from app.mcp.catalog import build_tool_definitions
from app.power.application.power_sequence import PowerSequence
from app.routes.dependencies import provide_power_sequence
from tests.power.power_fakes import FakeHouse, create_sequence
from tests.route_fakes import override_provider


@pytest.fixture
def house() -> FakeHouse:
    return FakeHouse()


@pytest.fixture
def sequence(provider_overrides, house) -> PowerSequence:
    real = create_sequence(house)
    override_provider(provider_overrides, provide_power_sequence, real)
    return real


async def test_the_sequence_can_be_read(client, sequence, house):
    house.on = {"strip"}
    body = (await client.get("/api/control/power-sequence")).json()
    assert body["phase"] == "standby"
    assert [(step["key"], step["state"]) for step in body["steps"]] == [
        ("strip", "ready"),
        ("pi", "off"),
        ("printer", "off"),
    ]


async def test_starting_powers_the_chain_and_the_answer_is_the_state_after_the_command(client, sequence, house):
    response = await client.post("/api/control/power-sequence/start")
    assert response.json()["phase"] == "starting"
    await sequence.wait()
    assert house.done == ["on strip", "on pi", "on printer"]
    assert (await client.get("/api/control/power-sequence")).json()["phase"] == "ready"


async def test_shutting_down_cuts_the_power_and_the_answer_is_the_state_after_the_command(client, sequence, house):
    house.on = {"strip", "pi", "printer"}
    house.booted_at = 0.0
    response = await client.post("/api/control/power-sequence/shut-down")
    assert response.json()["phase"] == "shutting_down"
    await sequence.wait()
    assert house.on == set()
    assert house.done == ["off printer", "power cut expected", "/machine/shutdown", "off pi", "off strip"]


async def test_stopping_leaves_everything_as_it_is_and_the_sequence_idle(client, sequence, house):
    house.boot_seconds = 1000
    house.time_passes = False
    await client.post("/api/control/power-sequence/start")
    response = await client.post("/api/control/power-sequence/stop")
    assert response.json()["phase"] == "standby"
    assert "on printer" not in house.done


async def test_shutting_down_during_a_print_is_a_conflict(client, sequence, house):
    house.on = {"strip", "pi", "printer"}
    house.print_state = "printing"
    response = await client.post("/api/control/power-sequence/shut-down")
    assert (response.status_code, response.json()["detail"]) == (409, "A print is running")
    assert house.done == []
    assert house.on == {"strip", "pi", "printer"}


async def test_a_command_while_the_other_sequence_runs_is_a_conflict(client, sequence, house):
    house.boot_seconds = 1000
    house.time_passes = False
    await client.post("/api/control/power-sequence/start")
    response = await client.post("/api/control/power-sequence/shut-down")
    assert response.status_code == 409
    await sequence.stop()


def test_an_assistant_needs_approval_and_a_confirmation_to_shut_everything_down():
    tools = {tool.name: tool for tool in build_tool_definitions(app.openapi())}
    shut_down = tools["shut_down_printer"]
    assert shut_down.needs_approval and shut_down.is_destructive
    assert {"get_power_sequence", "start_printer_power", "stop_power_sequence"} <= set(tools)
