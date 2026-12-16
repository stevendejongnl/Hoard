from app.printing.domain.printer_state import merge_printer_state, merge_temperatures, print_ended_message


def test_a_status_without_printer_fields_gives_the_state_of_an_idle_printer() -> None:
    assert merge_printer_state({}, {}) == {
        "state": "standby",
        "filename": "",
        "progress": 0,
        "layer": None,
        "layer_total": None,
        "time_remaining": 0,
        "filament_used": 0,
        "speed": 0,
        "z_position": 0,
    }


def test_the_merge_leaves_the_previous_state_as_it_was() -> None:
    previous = {"state": "printing"}
    merge_printer_state(previous, {"print_stats": {"state": "paused"}})
    assert previous == {"state": "printing"}


def test_a_temperature_that_is_not_in_the_update_keeps_the_previous_value() -> None:
    assert merge_temperatures({"bed_target": 60}, {"temperature": 20.06}, {}) == {
        "hotend_actual": 20.1,
        "hotend_target": 0,
        "bed_actual": 0,
        "bed_target": 60,
    }


def test_the_message_of_an_ended_print_names_the_file() -> None:
    assert print_ended_message({"state": "error", "filename": "a.gcode"}) == ("Print failed", "a.gcode hit an error.")
