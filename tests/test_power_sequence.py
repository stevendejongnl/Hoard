import asyncio
from typing import Any

import pytest

from app.power_sequence import PowerSequence, PrintRunningError, SequenceBusyError, find_chain
from app.switches import SwitchDefinition, read_switch_definitions

SETTING = """[
 {"label": "Strip", "entity": "switch.strip"},
 {"label": "Pi", "entity": "switch.pi", "requires": "Strip", "ready": "moonraker", "shutdown": "host", "timeout": 60},
 {"label": "Printer", "printer": true, "requires": "Pi", "ready": "klipper"},
 {"label": "Dryer", "entity": "switch.dryer", "requires": "Strip"}
]"""


def definitions() -> list[SwitchDefinition]:
    return read_switch_definitions(SETTING, "switch.printer")


class FakeHouse:
    """The switches, the Pi behind one of them and the Klipper behind another, with one log of what was done."""

    def __init__(self, on: tuple[str, ...] = ()) -> None:
        self.on = set(on)
        self.done: list[str] = []
        self.now = 0.0
        self.boot_seconds = 4.0
        self.booted_at = 0.0 if "pi" in self.on else None
        self.halted = False
        self.klipper_ready = True
        self.shutdown_failure: Exception | None = None
        self.halt_works = True
        self.print_state = "standby"
        self.unreadable: set[str] = set()
        self.turn_off_failure: Exception | None = None

    def clock(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.now += seconds
        await asyncio.sleep(0)

    async def state(self, definition: SwitchDefinition) -> str:
        if definition.key in self.unreadable:
            return "unknown"
        return "on" if definition.key in self.on else "off"

    async def turn_on(self, definition: SwitchDefinition) -> None:
        self.done.append(f"on {definition.key}")
        self.on.add(definition.key)
        if definition.key == "pi":
            self.booted_at, self.halted = self.now + self.boot_seconds, False

    async def turn_off(self, definition: SwitchDefinition) -> None:
        if self.turn_off_failure:
            raise self.turn_off_failure
        self.done.append(f"off {definition.key}")
        self.on.discard(definition.key)
        if definition.key == "pi":
            self.booted_at = None

    def moonraker_answers(self) -> bool:
        return not self.halted and self.booted_at is not None and self.now >= self.booted_at

    async def get(self, path: str, **params: Any) -> Any:
        if not self.moonraker_answers():
            raise ConnectionError("no answer")
        klipper_up = self.klipper_ready and "printer" in self.on
        return {"klippy_state": "ready" if klipper_up else "disconnected"}

    async def post(self, path: str, **data: Any) -> Any:
        if self.shutdown_failure:
            raise self.shutdown_failure
        self.done.append(path)
        self.halted = self.halt_works
        return {}

    def note_power_cut(self) -> None:
        self.done.append("power cut expected")

    async def wait_until_ready(self) -> bool:
        await self.sleep(2)
        return self.klipper_ready and "printer" in self.on


def create_sequence(house: FakeHouse) -> PowerSequence:
    return PowerSequence(
        definitions,
        switches=house,
        klipper=house,
        printer_power=house,
        read_print_state=lambda: house.print_state,
        sleep=house.sleep,
        clock=house.clock,
    )


def states_of(description: dict) -> list[tuple[str, str]]:
    return [(step["key"], step["state"]) for step in description["steps"]]


async def test_the_chain_is_what_the_printer_needs_from_the_first_switch_to_the_printer():
    assert [item.key for item in find_chain(definitions())] == ["strip", "pi", "printer"]


async def test_nothing_powered_but_the_strip_is_standby():
    description = await create_sequence(FakeHouse(on=("strip",))).describe()
    assert description["phase"] == "standby"
    assert states_of(description) == [("strip", "ready"), ("pi", "off"), ("printer", "off")]
    assert [(step["label"], step["wait"]) for step in description["steps"]] == [
        ("Strip", ""),
        ("Pi", "moonraker"),
        ("Printer", "klipper"),
    ]


async def test_starting_powers_each_step_after_the_one_before_is_ready():
    house = FakeHouse()
    sequence = create_sequence(house)
    sequence.start()
    await sequence.wait()
    assert house.done == ["on strip", "on pi", "on printer"]
    description = await sequence.describe()
    assert description["phase"] == "ready"
    assert description["started_in_seconds"] >= 4


async def test_while_the_pi_boots_the_sequence_says_that_it_waits_for_it():
    house = FakeHouse()
    house.boot_seconds = 1000
    sequence = create_sequence(house)
    sequence.start()
    for _ in range(5):
        await asyncio.sleep(0)
    description = await sequence.describe()
    assert description["phase"] == "starting"
    assert states_of(description)[1:] == [("pi", "waiting"), ("printer", "off")]
    await sequence.stop()
    assert (await sequence.describe())["phase"] == "standby"
    assert "on printer" not in house.done


async def test_a_pi_that_never_answers_stops_the_sequence_there():
    house = FakeHouse()
    house.boot_seconds = 1000
    sequence = create_sequence(house)
    sequence.start()
    await sequence.wait()
    description = await sequence.describe()
    assert description["phase"] == "failed"
    assert description["error"] == "no answer from Moonraker after 1 min"
    assert states_of(description)[1:] == [("pi", "failed"), ("printer", "off")]
    assert "on printer" not in house.done


async def test_a_klipper_that_does_not_get_ready_fails_the_printer_step():
    house = FakeHouse()
    house.klipper_ready = False
    sequence = create_sequence(house)
    sequence.start()
    await sequence.wait()
    assert (await sequence.describe())["error"] == "Klipper was not ready after 3 min"


async def test_a_failed_step_is_forgotten_when_everything_got_ready_after_all():
    house = FakeHouse()
    house.klipper_ready = False
    sequence = create_sequence(house)
    sequence.start()
    await sequence.wait()
    house.klipper_ready = True
    assert (await sequence.describe())["phase"] == "ready"


async def test_shutting_down_halts_the_pi_before_its_power_and_the_rest_is_cut():
    house = FakeHouse(on=("strip", "pi", "printer", "dryer"))
    sequence = create_sequence(house)
    sequence.shut_down()
    await sequence.wait()
    assert house.done == [
        "off printer",
        "power cut expected",
        "/machine/shutdown",
        "off pi",
        "off dryer",
        "off strip",
    ]
    assert house.now >= 15
    assert (await sequence.describe())["phase"] == "standby"


async def test_a_pi_switch_that_cannot_be_read_is_not_halted_and_keeps_its_power():
    house = FakeHouse(on=("strip", "pi", "printer"))
    house.unreadable = {"pi"}
    sequence = create_sequence(house)
    sequence.shut_down()
    await sequence.wait()
    description = await sequence.describe()
    assert description["phase"] == "failed"
    assert "off pi" not in house.done
    assert "off strip" not in house.done


async def test_a_printer_switch_that_does_not_turn_off_leaves_no_power_cut_expected():
    house = FakeHouse(on=("strip", "pi", "printer"))
    house.turn_off_failure = RuntimeError("home assistant refused")
    sequence = create_sequence(house)
    sequence.shut_down()
    await sequence.wait()
    assert "power cut expected" not in house.done


async def test_a_pi_that_does_not_go_away_keeps_its_power():
    house = FakeHouse(on=("strip", "pi", "printer"))
    house.halt_works = False
    sequence = create_sequence(house)
    sequence.shut_down()
    await sequence.wait()
    description = await sequence.describe()
    assert description["phase"] == "failed"
    assert description["error"] == "Moonraker still answered after 1 min"
    assert "off pi" not in house.done


async def test_a_refused_shutdown_keeps_the_power_of_the_pi():
    house = FakeHouse(on=("strip", "pi"))
    house.shutdown_failure = RuntimeError("not allowed")
    sequence = create_sequence(house)
    sequence.shut_down()
    await sequence.wait()
    assert (await sequence.describe())["error"] == "not allowed"
    assert house.done == []


async def test_shutting_down_is_refused_while_a_print_runs():
    house = FakeHouse(on=("strip", "pi", "printer"))
    house.print_state = "printing"
    sequence = create_sequence(house)
    assert (await sequence.describe())["phase"] == "printing"
    with pytest.raises(PrintRunningError):
        await sequence.check_may_shut_down()


async def test_a_print_state_left_over_from_a_printer_without_power_locks_nothing():
    house = FakeHouse(on=("strip", "pi"))
    house.print_state = "printing"
    sequence = create_sequence(house)
    assert (await sequence.describe())["phase"] == "standby"
    await sequence.check_may_shut_down()


async def test_a_halted_pi_that_kept_its_power_is_power_cycled_by_the_next_start():
    house = FakeHouse(on=("strip", "pi"))
    sequence = create_sequence(house)
    sequence.shut_down()
    for _ in range(3):
        await asyncio.sleep(0)
    await sequence.stop()
    assert "pi" in house.on
    house.done.clear()
    sequence.start()
    await sequence.wait()
    assert house.done == ["off pi", "on pi", "on printer"]


async def test_a_second_start_changes_nothing_and_a_shutdown_waits_for_the_start_to_be_stopped():
    house = FakeHouse()
    house.boot_seconds = 1000
    sequence = create_sequence(house)
    sequence.start()
    sequence.start()
    with pytest.raises(SequenceBusyError):
        sequence.shut_down()
    await sequence.stop()


async def test_the_description_says_which_run_failed_and_which_step_is_a_computer_that_gets_shut_down():
    house = FakeHouse(on=("strip", "pi"))
    house.shutdown_failure = RuntimeError("not allowed")
    sequence = create_sequence(house)
    before = await sequence.describe()
    assert before["failed_run"] is None
    assert [step["shuts_down_host"] for step in before["steps"]] == [False, True, False]
    sequence.shut_down()
    await sequence.wait()
    assert (await sequence.describe())["failed_run"] == "shutting_down"
