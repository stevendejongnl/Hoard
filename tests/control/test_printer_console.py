"""The use cases of the Control page, on a fake of the line to the printer."""

import pytest

from app.control.application.printer_console import PrinterConsole
from app.control.domain.errors import (
    CalibrationStepNotFoundError,
    LogNotFoundError,
    NothingToSaveError,
    PrinterFailedError,
    PrinterLockedError,
    PrinterObjectMissingError,
)
from tests.control.control_fakes import FakePowerForPrint, FakePrinterLine, FakeRestartNotes

QUERY = "/printer/objects/query"
SCRIPT = "/printer/gcode/script"


def state_answer(state: str) -> dict:
    return {"status": {"print_stats": {"state": state}}}


def console_of(answers: dict | None = None) -> tuple[PrinterConsole, FakePrinterLine, FakeRestartNotes]:
    line = FakePrinterLine(answers)
    notes = FakeRestartNotes()
    return PrinterConsole(line, notes, FakePowerForPrint()), line, notes


async def test_the_lock_follows_the_print_state():
    console, _, _ = console_of({QUERY: state_answer("printing")})
    assert await console.lock_state() == {"locked": True, "state": "printing"}
    console, _, _ = console_of({QUERY: state_answer("standby")})
    assert await console.lock_state() == {"locked": False, "state": "standby"}


async def test_a_state_that_cannot_be_read_is_a_failed_request_and_a_missing_object_is_named():
    console, _, _ = console_of({QUERY: RuntimeError("offline")})
    with pytest.raises(PrinterFailedError) as failure:
        await console.read_print_state()
    assert (failure.value.status_code, failure.value.text) == (502, "offline")
    console, _, _ = console_of({QUERY: {"status": {}}})
    with pytest.raises(PrinterObjectMissingError) as missing:
        await console.read_print_state()
    assert missing.value.name == "print_stats"


@pytest.mark.parametrize("state", ["printing", "paused"])
async def test_a_busy_printer_refuses_to_be_idle(state):
    console, _, _ = console_of({QUERY: state_answer(state)})
    with pytest.raises(PrinterLockedError):
        await console.require_idle()


async def test_an_idle_printer_passes():
    console, _, _ = console_of({QUERY: state_answer("standby")})
    await console.require_idle()


async def test_a_script_is_posted_to_the_printer():
    console, line, _ = console_of()
    assert await console.run_script("G28") == {"ok": True}
    assert line.commanded == [(SCRIPT, {"script": "G28"})]


async def test_a_calibration_step_runs_its_script_and_an_unknown_one_is_refused():
    console, line, _ = console_of()
    await console.run_calibration("bed_mesh")
    assert line.commanded == [(SCRIPT, {"script": "BED_MESH_CALIBRATE"})]
    with pytest.raises(CalibrationStepNotFoundError):
        await console.run_calibration("nope")
    assert len(line.commanded) == 1


async def test_saving_the_config_needs_a_pending_change():
    console, line, notes = console_of({QUERY: {"status": {"configfile": {"save_config_pending": False}}}})
    with pytest.raises(NothingToSaveError):
        await console.save_config()
    assert (line.commanded, notes.notes) == ([], 0)


async def test_saving_the_config_runs_the_script_and_notes_the_restart():
    configfile = {"save_config_pending": True, "save_config_pending_items": {}, "settings": {}}
    console, line, notes = console_of({QUERY: {"status": {"configfile": configfile}}})
    assert await console.save_config() == {"ok": True}
    assert line.commanded == [(SCRIPT, {"script": "SAVE_CONFIG"})]
    assert notes.notes == 1


async def test_the_pending_changes_and_the_probe_offset_come_from_the_config_file():
    configfile = {
        "save_config_pending": True,
        "save_config_pending_items": {"probe": {"z_offset": "-1.2"}},
        "settings": {"probe": {"z_offset": -1.0}},
    }
    console, _, _ = console_of({QUERY: {"status": {"configfile": configfile}}})
    assert (await console.pending_changes())["changes"][0]["old"] == "-1.0"
    assert await console.probe_offset() == {"section": "probe", "z_offset": "-1.0"}


async def test_a_restart_is_posted_and_makes_the_loss_of_klipper_expected():
    console, line, notes = console_of()
    assert await console.restart("/printer/firmware_restart") == {"ok": True}
    assert (line.commanded, notes.notes) == ([("/printer/firmware_restart", {})], 1)


async def test_a_restart_that_fails_is_not_noted():
    console, line, notes = console_of()
    line.command_failure = PrinterFailedError(502, "no")
    with pytest.raises(PrinterFailedError):
        await console.restart("/printer/restart")
    assert notes.notes == 0


async def test_a_command_answers_ok_or_the_answer_it_is_given():
    console, line, _ = console_of()
    assert await console.command("/printer/emergency_stop") == {"ok": True}
    assert await console.command("/printer/print/start", {"ok": True, "filename": "a.gcode"}, filename="a.gcode") == {
        "ok": True,
        "filename": "a.gcode",
    }
    assert line.commanded[1] == ("/printer/print/start", {"filename": "a.gcode"})


async def test_klipper_says_what_it_is_or_moonraker_says_it_for_klipper():
    console, _, _ = console_of({"/printer/info": {"state": "ready", "state_message": "ok"}})
    assert await console.klipper_state() == {"state": "ready", "message": "ok"}
    console, _, _ = console_of(
        {"/printer/info": RuntimeError("down"), "/server/info": {"klippy_state": "disconnected"}}
    )
    assert await console.klipper_state() == {"state": "disconnected", "message": ""}
    console, _, _ = console_of({"/printer/info": {"nothing": 1}, "/server/info": {"klippy_state": "startup"}})
    assert await console.klipper_state() == {"state": "startup", "message": ""}


async def test_klipper_state_explains_a_failure_of_both_questions():
    console, _, _ = console_of({"/printer/info": RuntimeError("down"), "/server/info": RuntimeError("worse")})
    with pytest.raises(PrinterFailedError) as failure:
        await console.klipper_state()
    assert failure.value.text == "worse"
    console, _, _ = console_of({"/printer/info": RuntimeError("down"), "/server/info": {}})
    with pytest.raises(PrinterFailedError):
        await console.klipper_state()


async def test_the_macros_ask_the_printer_and_fluidd_and_the_decoration_may_fail():
    answers = {
        "/printer/objects/list": {"objects": ["gcode_macro PARK"]},
        QUERY: RuntimeError("no config"),
        "/server/database/item": RuntimeError("no fluidd"),
    }
    console, _, _ = console_of(answers)
    assert await console.macros() == [{"name": "PARK", "description": "", "category": ""}]


async def test_the_status_reads_the_fans_first_and_asks_for_them_all():
    status = {
        "print_stats": {"state": "standby"},
        "toolhead": {"position": [0, 0, 0], "homed_axes": ""},
        "extruder": {"temperature": 20, "target": 0},
        "heater_bed": {"temperature": 20, "target": 0},
        "fan": {"speed": 0},
        "fan_generic a": {"speed": 1},
        "gcode_move": {"speed_factor": 1, "extrude_factor": 1, "homing_origin": [0, 0, 0]},
        "manual_probe": {"is_active": False, "z_position": 0},
    }
    console, line, _ = console_of({"/printer/objects/list": {"objects": ["fan_generic a"]}, QUERY: {"status": status}})
    answer = await console.status()
    assert [fan["key"] for fan in answer["fans"]] == ["", "a"]
    assert "fan_generic a" in line.asked[1][1]


async def test_a_status_with_a_missing_object_names_it():
    console, _, _ = console_of({"/printer/objects/list": {"objects": []}, QUERY: {"status": {}}})
    with pytest.raises(PrinterObjectMissingError):
        await console.status()


async def test_the_console_lines_and_the_bed_mesh_are_what_the_printer_answers():
    answers = {"/server/gcode_store": {"gcode_store": [{"message": "ok"}]}, QUERY: {"status": {"bed_mesh": {"a": 1}}}}
    console, line, _ = console_of(answers)
    assert await console.console_lines() == [{"message": "ok"}]
    assert line.asked[0] == ("/server/gcode_store", {"count": 300})
    assert await console.bed_mesh() == {"a": 1}


@pytest.mark.parametrize("name", ["klippy", "moonraker"])
async def test_a_log_of_klipper_or_moonraker_is_read_from_the_printer(name):
    console, line, _ = console_of()
    line.logs = {name: b"text"}
    assert await console.download_log(name) == b"text"


async def test_another_log_name_is_refused_before_the_printer_is_asked():
    console, line, _ = console_of()
    with pytest.raises(LogNotFoundError):
        await console.download_log("passwd")
    assert line.downloaded == []


async def test_a_log_the_printer_does_not_give_is_a_failed_request():
    console, _, _ = console_of()
    with pytest.raises(PrinterFailedError):
        await console.download_log("klippy")


async def test_the_web_clients_are_linked_on_the_address_of_the_printer_without_its_port():
    config = {"update_manager client fluidd": {}, "update_manager mainsail": {}}
    console, _, _ = console_of({"/server/config": {"config": config}})
    assert await console.web_clients() == [
        {"name": "Fluidd", "url": "http://printer.test"},
        {"name": "Mainsail", "url": "http://printer.test"},
    ]


@pytest.mark.parametrize("answer", [RuntimeError("offline"), {}, {"nothing": 1}, None, []])
async def test_a_printer_that_does_not_say_its_config_has_no_web_clients(answer):
    console, _, _ = console_of({"/server/config": answer})
    assert await console.web_clients() == []


async def test_a_print_is_started_after_the_power_is_on():
    journal: list[str] = []
    console = PrinterConsole(FakePrinterLine(journal=journal), FakeRestartNotes(), FakePowerForPrint(journal))
    assert await console.start_print("a.gcode") == {"ok": True, "filename": "a.gcode"}
    assert journal == ["power on", "/printer/print/start"]


async def test_a_print_is_not_started_when_the_power_step_fails():
    line = FakePrinterLine()
    power = FakePowerForPrint(failure=RuntimeError("not ready"))
    console = PrinterConsole(line, FakeRestartNotes(), power)
    with pytest.raises(RuntimeError, match="not ready"):
        await console.start_print("a.gcode")
    assert line.commanded == []
