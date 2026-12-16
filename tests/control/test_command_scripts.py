import pytest

from app.control.domain.commands import (
    CALIBRATION_STEPS,
    babystep_script,
    extrude_script,
    fan_script,
    flow_script,
    heater_limit_text,
    home_script,
    is_locked,
    move_script,
    probe_script,
    speed_script,
    temperature_script,
)


def test_a_print_locks_the_printer_and_a_pause_does_too():
    assert [is_locked(state) for state in ("printing", "paused", "standby", "complete", "error")] == [
        True,
        True,
        False,
        False,
        False,
    ]


def test_a_move_is_relative_and_goes_back_to_absolute():
    assert move_script("x", 10, 6000) == "G91\nG1 X10 F6000\nG90"
    assert move_script("z", -0.5, 300) == "G91\nG1 Z-0.5 F300\nG90"


def test_home_names_the_axes_or_homes_all():
    assert home_script([]) == "G28"
    assert home_script(["x", "z"]) == "G28 X Z"


def test_extrude_is_relative_to_the_filament():
    assert extrude_script(5, 300) == "M83\nG1 E5 F300"
    assert extrude_script(-2.5, 60) == "M83\nG1 E-2.5 F60"


def test_a_heater_target_is_a_script_line():
    assert temperature_script("extruder", 200) == "SET_HEATER_TEMPERATURE HEATER=extruder TARGET=200"
    assert temperature_script("heater_bed", 60.5) == "SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=60.5"


def test_a_target_above_the_limit_of_its_heater_has_a_text_and_one_below_has_none():
    assert heater_limit_text("extruder", 301) == "The nozzle goes up to 300 °C, not 301 °C"
    assert heater_limit_text("heater_bed", 130.5) == "The bed goes up to 130 °C, not 130.5 °C"
    assert heater_limit_text("extruder", 300) is None


def test_speed_and_flow_are_percentages():
    assert speed_script(110) == "M220 S110"
    assert flow_script(95) == "M221 S95"


def test_the_part_fan_is_a_byte_and_a_named_fan_is_a_fraction():
    assert fan_script(50, None) == "M106 S128"
    assert fan_script(100, "") == "M106 S255"
    assert fan_script(25, "chamber") == "SET_FAN_SPEED FAN=chamber SPEED=0.25"


def test_a_babystep_adjusts_the_z_offset_and_moves():
    assert babystep_script(0.05) == "SET_GCODE_OFFSET Z_ADJUST=0.05 MOVE=1"


@pytest.mark.parametrize(("direction", "sign"), [("up", "+"), ("down", "-")])
def test_a_probe_step_goes_up_or_down(direction, sign):
    assert probe_script(direction, 0.1) == f"TESTZ Z={sign}0.1"


def test_a_calibration_step_has_its_script():
    assert CALIBRATION_STEPS["bed_mesh"] == "BED_MESH_CALIBRATE"
    assert CALIBRATION_STEPS["apply_probe_offset"] == "Z_OFFSET_APPLY_PROBE"
    assert len(CALIBRATION_STEPS) == 7
