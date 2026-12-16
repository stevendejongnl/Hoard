from app.control.domain.macros import describe_macros, visible_macros
from app.control.domain.status import describe_status, list_fan_objects
from app.control.domain.web_clients import find_installed_clients

PRINTER_STATUS = {
    "print_stats": {"state": "printing"},
    "toolhead": {"position": [1.0, 2.0, 3.0, 4.0], "homed_axes": "xyz"},
    "extruder": {"temperature": 209.96, "target": 210.0},
    "heater_bed": {"temperature": 59.04, "target": 60.0},
    "fan": {"speed": 0.5},
    "fan_generic chamber": {"speed": 0.25},
    "gcode_move": {"speed_factor": 1.1, "extrude_factor": 0.95, "homing_origin": [0, 0, -0.2]},
    "manual_probe": {"is_active": False, "z_position": 0.0},
}


def test_only_the_generic_fans_are_listed_in_order():
    objects = ["fan", "fan_generic two", "heater_bed", "fan_generic one"]
    assert list_fan_objects(objects) == ["fan_generic one", "fan_generic two"]


def test_the_status_has_what_the_cards_show():
    status = describe_status(PRINTER_STATUS, ["fan_generic chamber"])
    assert status["state"] == "printing"
    assert status["locked"] is True
    assert status["position"] == {"x": 1.0, "y": 2.0, "z": 3.0}
    assert status["homed"] == "xyz"
    assert status["heaters"] == [
        {"key": "extruder", "label": "Nozzle", "temperature": 210.0, "target": 210.0},
        {"key": "heater_bed", "label": "Bed", "temperature": 59.0, "target": 60.0},
    ]
    assert (status["speed_percent"], status["flow_percent"], status["z_offset"]) == (110, 95, -0.2)
    assert status["manual_probe"] == {"active": False, "z": 0.0}
    assert status["fans"] == [
        {"key": "", "label": "Part fan", "percent": 50},
        {"key": "chamber", "label": "chamber", "percent": 25},
    ]


def test_a_macro_that_starts_with_an_underscore_is_hidden_and_the_rest_is_sorted():
    objects = ["gcode_macro PARK", "gcode_macro _HELPER", "extruder", "gcode_macro CLEAN"]
    assert visible_macros(objects) == ["CLEAN", "PARK"]


def test_a_macro_has_the_description_of_the_printer_config_unless_it_is_the_default():
    settings = {
        "gcode_macro park": {"description": "Park the head"},
        "gcode_macro clean": {"description": "G-Code macro"},
    }
    macros = describe_macros(["gcode_macro PARK", "gcode_macro CLEAN"], settings, {})
    assert macros == [
        {"name": "CLEAN", "description": "", "category": ""},
        {"name": "PARK", "description": "Park the head", "category": ""},
    ]


def test_macros_follow_the_categories_of_fluidd_and_a_hidden_macro_is_left_out():
    fluidd = {
        "categories": [{"id": "a", "name": "Print"}, {"id": "b", "name": "Care"}],
        "stored": [
            {"name": "park", "categoryId": "b"},
            {"name": "clean", "categoryId": "a"},
            {"name": "secret", "visible": False},
        ],
    }
    objects = ["gcode_macro PARK", "gcode_macro CLEAN", "gcode_macro SECRET", "gcode_macro OTHER"]
    names = [(macro["name"], macro["category"]) for macro in describe_macros(objects, {}, fluidd)]
    assert names == [("CLEAN", "Print"), ("PARK", "Care"), ("OTHER", "")]


def test_fluidd_and_mainsail_are_found_in_the_update_manager_sections():
    assert find_installed_clients({"update_manager fluidd": {}, "update_manager mainsail": {}}) == [
        "Fluidd",
        "Mainsail",
    ]
    assert find_installed_clients({"update_manager klipper": {}}) == []
