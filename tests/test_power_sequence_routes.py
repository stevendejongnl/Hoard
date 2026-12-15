import pytest

from app.main import app
from app.mcp.catalog import build_tool_definitions
from app.power_sequence import PrintRunningError, SequenceBusyError
from app.routes.dependencies import provide_power_sequence
from tests.route_fakes import override_provider


class FakeSequence:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.printing = False
        self.busy = False

    def start(self) -> None:
        self._command("start")

    def shut_down(self) -> None:
        self._command("shut_down")

    def _command(self, name: str) -> None:
        if self.busy:
            raise SequenceBusyError("Stop the sequence that is running first")
        self.calls.append(name)

    async def check_may_shut_down(self) -> None:
        if self.printing:
            raise PrintRunningError

    async def stop(self) -> None:
        self.calls.append("stop")

    async def describe(self) -> dict:
        return {"phase": "standby", "steps": []}


@pytest.fixture
def sequence(provider_overrides) -> FakeSequence:
    fake = FakeSequence()
    override_provider(provider_overrides, provide_power_sequence, fake)
    return fake


async def test_the_sequence_can_be_read_started_shut_down_and_stopped(client, sequence):
    assert (await client.get("/api/control/power-sequence")).json() == {"phase": "standby", "steps": []}
    for command in ("start", "shut-down", "stop"):
        response = await client.post(f"/api/control/power-sequence/{command}")
        assert response.json() == {"phase": "standby", "steps": []}
    assert sequence.calls == ["start", "shut_down", "stop"]


async def test_shutting_down_during_a_print_is_a_conflict(client, sequence):
    sequence.printing = True
    response = await client.post("/api/control/power-sequence/shut-down")
    assert (response.status_code, response.json()["detail"]) == (409, "A print is running")
    assert sequence.calls == []


async def test_a_command_while_the_other_sequence_runs_is_a_conflict(client, sequence):
    sequence.busy = True
    assert (await client.post("/api/control/power-sequence/start")).status_code == 409


def test_an_assistant_needs_approval_and_a_confirmation_to_shut_everything_down():
    tools = {tool.name: tool for tool in build_tool_definitions(app.openapi())}
    shut_down = tools["shut_down_printer"]
    assert shut_down.needs_approval and shut_down.is_destructive
    assert {"get_power_sequence", "start_printer_power", "stop_power_sequence"} <= set(tools)
