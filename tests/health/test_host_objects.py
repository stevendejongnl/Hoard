import pytest

from app.health.domain.host_objects import is_shown_object


@pytest.mark.parametrize("name", ["mcu toolboard", "extruder1", "tmc2209 stepper_x", "toolhead", "print_stats"])
def test_an_object_that_the_system_page_shows(name: str):
    assert is_shown_object(name)


@pytest.mark.parametrize("name", ["gcode_move", "some_future_object", "bed_mesh default"])
def test_an_object_that_the_system_page_leaves_out(name: str):
    assert not is_shown_object(name)
