import asyncio

import pytest

from app.power.domain.power_sequence import PrintRunningError, SequenceBusyError, find_chain
from tests.power.power_fakes import FakeHouse, create_sequence, definitions


async def yield_until(condition, turns: int = 200) -> None:
    """Lets the sequence run until the state that a test wants to inspect is reached."""
    for _ in range(turns):
        if await condition():
            return
        await asyncio.sleep(0)
    raise AssertionError("The sequence did not reach the state in time")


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

    async def pi_is_waited_for() -> bool:
        return ("pi", "waiting") in states_of(await sequence.describe())

    await yield_until(pi_is_waited_for)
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

    async def pi_was_told_to_halt() -> bool:
        return "/machine/shutdown" in house.done

    await yield_until(pi_was_told_to_halt)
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
