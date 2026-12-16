"""The cost of a print comes from the first row of the history for its file name."""

from app.projects.domain.print_stats import PrintStats, first_cost_of_file


def test_the_first_row_of_the_file_name_gives_the_cost():
    history = [{"filename": "a.gcode", "cost_total": 1.0}, {"filename": "b.gcode", "cost_total": 2.0}]
    assert first_cost_of_file(history, "b.gcode") == 2.0


def test_the_first_row_wins_even_without_a_cost():
    history = [{"filename": "a.gcode"}, {"filename": "a.gcode", "cost_total": 5.0}]
    assert first_cost_of_file(history, "a.gcode") is None


def test_no_row_or_no_file_name_gives_no_cost():
    assert first_cost_of_file([{"filename": "a.gcode", "cost_total": 1.0}], "z.gcode") is None
    assert first_cost_of_file([{"filename": "", "cost_total": 1.0}], "") is None


def test_the_stats_of_a_print_start_empty():
    assert PrintStats() == PrintStats(duration_s=None, filament_g=None, cost_total=None)
