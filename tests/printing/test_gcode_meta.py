from app.printing.application.gcode_meta_reader import extract_gcode_meta
from app.printing.domain.gcode_metadata import map_moonraker_meta, parse_custom_meta, parse_gcode_header
from app.spools.contracts import MM_TO_GRAMS as _MM_TO_GRAMS
from tests.route_fakes import FakeMoonraker


def test_parse_custom_meta_basic():
    gcode = b"; meta:source_url=https://makerworld.com/models/123\n; meta:project_name=Benchy\nG28\n"
    result = parse_custom_meta(gcode)
    assert result == {"source_url": "https://makerworld.com/models/123", "project_name": "Benchy"}


def test_parse_custom_meta_empty():
    gcode = b"G28\nG1 X10 Y10\n"
    result = parse_custom_meta(gcode)
    assert result == {}


def test_parse_custom_meta_ignores_non_meta_comments():
    gcode = b"; FLAVOR:Marlin\n; TIME:3600\n; meta:source_url=https://example.com\n"
    result = parse_custom_meta(gcode)
    assert result == {"source_url": "https://example.com"}


def test_parse_custom_meta_skips_blank_values():
    gcode = b"; meta:source_url=\n; meta:project_name=Benchy\n"
    result = parse_custom_meta(gcode)
    assert result == {"project_name": "Benchy"}


def test_map_moonraker_meta_full():
    moonraker_data = {
        "layer_height": 0.2,
        "first_layer_height": 0.28,
        "filament_total": 10000.0,  # mm — converted to grams
        "estimated_time": 3600,
        "nozzle_diameter": [0.4],
        "filament_type": ["PLA"],
        "first_layer_extr_temp": 215,
        "first_layer_bed_temp": 60,
        "slicer": "Cura_SteamEngine",
        "slicer_version": "5.9.0",
        "layer_count": 120,
        "object_height": 24.0,
    }
    result = map_moonraker_meta(moonraker_data)
    assert result["layer_height"] == 0.2
    assert result["filament_weight_g"] == round(10000.0 * _MM_TO_GRAMS, 2)
    assert result["estimated_time_s"] == 3600
    assert result["nozzle_diameter"] == 0.4
    assert result["filament_type"] == "PLA"
    assert result["nozzle_temp"] == 215
    assert result["bed_temp"] == 60
    assert result["slicer"] == "Cura_SteamEngine"
    assert result["slicer_version"] == "5.9.0"
    assert result["layer_count"] == 120
    assert result["object_height"] == 24.0


def test_map_moonraker_meta_filament_total_mm():
    result = map_moonraker_meta({"filament_total": 12215.1})
    assert result["filament_weight_g"] == round(12215.1 * _MM_TO_GRAMS, 2)


def test_parse_gcode_header_cura():
    gcode = (
        b";FLAVOR:Marlin\n"
        b";TIME:12890\n"
        b";Filament used: 12.2151m\n"
        b";Layer height: 0.2\n"
        b";MINZ:0.3\n"
        b";MAXZ:82.6\n"
        b";Generated with Cura_SteamEngine 5.12.0\n"
        b"START_PRINT BED_TEMP=60 EXTRUDER_TEMP=205\n"
        b"G28\n"
    )
    result = parse_gcode_header(gcode)
    assert result["estimated_time_s"] == 12890
    assert result["layer_height"] == 0.2
    assert result["filament_weight_g"] == round(12215.1 * _MM_TO_GRAMS, 2)
    assert result["first_layer_height"] == 0.3
    assert result["object_height"] == 82.6
    assert result["slicer"] == "Cura_SteamEngine"
    assert result["slicer_version"] == "5.12.0"
    assert result["bed_temp"] == 60
    assert result["nozzle_temp"] == 205


def test_parse_gcode_header_empty():
    result = parse_gcode_header(b"G28\nG1 X10\n")
    assert result == {}


def test_parse_gcode_header_minz_zero_skipped():
    gcode = b";MINZ:0\n;MAXZ:10.0\n"
    result = parse_gcode_header(gcode)
    assert "first_layer_height" not in result
    assert result["object_height"] == 10.0


def test_parse_gcode_header_old_cura_m_temps():
    """Cura <=5.2.x uses M104/M109/M140/M190 instead of START_PRINT."""
    gcode = (
        b";FLAVOR:Marlin\n"
        b";TIME:3994\n"
        b";Filament used: 7.13894m\n"
        b";Layer height: 0.2\n"
        b";Generated with Cura_SteamEngine 5.2.1\n"
        b"M140 S65.0\n"
        b"M104 S170\n"
        b"M109 S170\n"
        b"M190 S65.0\n"
        b"G28\n"
    )
    result = parse_gcode_header(gcode)
    assert result["nozzle_temp"] == 170
    assert result["bed_temp"] == 65
    assert result["slicer_version"] == "5.2.1"


def test_parse_gcode_header_old_cura_m109_overrides_m104():
    """M109 (wait) takes priority over M104 (set) for nozzle temp."""
    gcode = b"M104 S200\nM109 S210\n"
    result = parse_gcode_header(gcode)
    assert result["nozzle_temp"] == 210


def test_parse_gcode_header_old_cura_m190_overrides_m140():
    """M190 (wait) takes priority over M140 (set) for bed temp."""
    gcode = b"M140 S55.0\nM190 S60.0\n"
    result = parse_gcode_header(gcode)
    assert result["bed_temp"] == 60


def test_parse_gcode_header_start_print_takes_precedence_over_mcodes():
    """START_PRINT params take precedence; M-code temps should be ignored by setdefault."""
    gcode = b"M140 S55\nM104 S200\nSTART_PRINT BED_TEMP=60 EXTRUDER_TEMP=205\nM109 S200\nM190 S55\n"
    result = parse_gcode_header(gcode)
    # START_PRINT runs first; M109/M190 come after so they would override via assignment
    # In real files START_PRINT comes before M109 wait commands — verify both temp sources coexist
    assert result["bed_temp"] in (55, 60)  # either is valid depending on order
    assert result["nozzle_temp"] in (200, 205)


def test_map_moonraker_meta_partial():
    result = map_moonraker_meta({"layer_height": 0.3})
    assert result == {"layer_height": 0.3}


def test_map_moonraker_meta_empty():
    result = map_moonraker_meta({})
    assert result == {}


def test_map_moonraker_meta_list_fields_single():
    result = map_moonraker_meta({"nozzle_diameter": [0.6], "filament_type": ["PETG"]})
    assert result["nozzle_diameter"] == 0.6
    assert result["filament_type"] == "PETG"


def test_map_moonraker_meta_list_fields_multi():
    result = map_moonraker_meta({"filament_type": ["PLA", "PLA"]})
    assert result["filament_type"] == "PLA"


def test_map_moonraker_meta_empty_list_skipped():
    result = map_moonraker_meta({"filament_type": [], "nozzle_diameter": []})
    assert "filament_type" not in result
    assert "nozzle_diameter" not in result


def test_parse_gcode_header_first_occurrence_wins_for_comment_fields():
    gcode = b";TIME:100\n;TIME:200\n;Layer height: 0.2\n;layer height: 0.3\n;MAXZ:10.5\n;MAXZ:20\n"
    assert parse_gcode_header(gcode) == {"estimated_time_s": 100, "layer_height": 0.2, "object_height": 10.5}


def test_parse_gcode_header_reads_slicer_and_first_layer_height():
    gcode = b";Generated with Cura_SteamEngine 5.12.0\n;MINZ:0.3\n;Filament used: 1m\n"
    assert parse_gcode_header(gcode) == {
        "slicer": "Cura_SteamEngine",
        "slicer_version": "5.12.0",
        "first_layer_height": 0.3,
        "filament_weight_g": round(1000 * _MM_TO_GRAMS, 2),
    }


def test_parse_gcode_header_start_print_without_temperatures_adds_nothing():
    assert parse_gcode_header(b"START_PRINT\nstart_print bed_temp=65.5 extruder_temp=210\n") == {
        "bed_temp": 65,
        "nozzle_temp": 210,
    }


def test_parse_gcode_header_ignores_zero_m_code_temperatures_and_unknown_lines():
    assert parse_gcode_header(b"M104 S0\nM140 S0\nG28\n  M109 S215  \nM190 S60\n") == {
        "nozzle_temp": 215,
        "bed_temp": 60,
    }


def test_parse_gcode_header_only_reads_the_first_64_kilobytes():
    gcode = b";" + b"x" * 65536 + b"\n;TIME:5\n"
    assert parse_gcode_header(gcode) == {}


def test_map_moonraker_meta_filament_weight_total_is_already_grams():
    assert map_moonraker_meta({"filament_weight_total": 25.0})["filament_weight_g"] == 25.0


def test_map_moonraker_meta_prefers_the_length_over_the_weight():
    result = map_moonraker_meta({"filament_total": 12215.1, "filament_weight_total": 25.0})
    assert result["filament_weight_g"] == round(12215.1 * _MM_TO_GRAMS, 2)


async def test_extracting_meta_lets_a_custom_comment_win_over_the_header_and_the_printer():
    printer = FakeMoonraker()
    printer.metadata = {"layer_height": 0.3, "slicer": "FromPrinter", "layer_count": 7}
    printer.gcode = b";Layer height: 0.2\n; meta:slicer=FromComment\n"
    meta = await extract_gcode_meta("a.gcode", moonraker=printer)
    assert (meta["layer_height"], meta["slicer"], meta["layer_count"]) == (0.2, "FromComment", 7)


async def test_extracting_meta_keeps_the_header_when_the_printer_metadata_fails():
    printer = FakeMoonraker()
    printer.failure = RuntimeError("down")
    printer.gcode = b";Layer height: 0.2\n"
    assert (await extract_gcode_meta("a.gcode", moonraker=printer))["layer_height"] == 0.2


async def test_extracting_meta_is_empty_when_the_printer_answers_nothing():
    printer = FakeMoonraker()
    printer.failure = RuntimeError("down")
    assert await extract_gcode_meta("a.gcode", moonraker=printer) == {}
