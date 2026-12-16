"""The pure rules of a print record: the cost lookup, the electricity and the photo file names."""

from datetime import UTC, datetime

from app.printing.domain.cost_lookup import find_cost, index_costs_by_file_and_minute
from app.printing.domain.cost_window import read_job_window
from app.printing.domain.electricity import ElectricityUsage, price_costs, read_recorded_usage
from app.printing.domain.photo_files import is_single_path_part, name_uploaded_photo

MINUTE = 29_000_000


def cost_row(minute: int, total: float) -> dict:
    moment = datetime.fromtimestamp(minute * 60, tz=UTC).isoformat().replace("+00:00", "Z")
    return {"filename": "part.gcode", "time": moment, "cost_total": total}


def test_the_cost_of_the_end_minute_wins_over_a_neighbour() -> None:
    costs = index_costs_by_file_and_minute([cost_row(MINUTE - 1, 1.0), cost_row(MINUTE, 2.0)])
    assert find_cost(costs, "part.gcode", MINUTE)["cost_total"] == 2.0


def test_the_earlier_neighbour_wins_over_the_later_one_at_the_same_distance() -> None:
    costs = index_costs_by_file_and_minute([cost_row(MINUTE + 2, 1.0), cost_row(MINUTE - 2, 2.0)])
    assert find_cost(costs, "part.gcode", MINUTE)["cost_total"] == 2.0


def test_there_is_no_cost_more_than_five_minutes_away() -> None:
    costs = index_costs_by_file_and_minute([cost_row(MINUTE + 6, 1.0)])
    assert find_cost(costs, "part.gcode", MINUTE) is None


def test_a_job_without_both_times_ends_now_and_lasted_an_hour_by_default() -> None:
    now = datetime(2026, 1, 1, 12, tzinfo=UTC)
    assert read_job_window({}, 0, now) == (datetime(2026, 1, 1, 11, tzinfo=UTC), now)


def test_the_costs_of_a_print_are_the_electricity_and_the_filament() -> None:
    usage = ElectricityUsage(energy_kwh=0.5, avg_watts=500.04, avg_eur_per_kwh=0.2)
    assert price_costs(usage, filament_g=10.0, cost_per_gram=0.03) == {
        "avg_watts": 500.0,
        "avg_eur_per_kwh": 0.2,
        "cost_electricity": 0.1,
        "cost_filament": 0.3,
        "cost_total": 0.4,
    }


def test_a_record_without_a_price_holds_no_usage() -> None:
    assert read_recorded_usage(None) is None
    assert read_recorded_usage({"cost_electricity": 0.5}) is None
    assert read_recorded_usage({"avg_eur_per_kwh": 0.25}) is None


def test_the_recorded_usage_follows_from_the_cost_and_the_price() -> None:
    usage = read_recorded_usage({"avg_eur_per_kwh": 0.25, "cost_electricity": 0.5, "avg_watts": 80})
    assert usage == ElectricityUsage(energy_kwh=2.0, avg_watts=80.0, avg_eur_per_kwh=0.25)


def test_a_name_with_a_separator_or_a_dot_segment_leaves_its_folder() -> None:
    assert is_single_path_part("shot.jpg")
    assert not any(is_single_path_part(name) for name in ("", ".", "..", "a/b", "a\\b", "a\0"))


def test_an_uploaded_photo_is_named_after_the_moment_and_the_last_part_of_its_name() -> None:
    assert name_uploaded_photo("../shot.jpg", 12.9) == "12_shot.jpg"
    assert name_uploaded_photo(None, 12.0) == "12_photo.jpg"
