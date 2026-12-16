"""The temperature history: its samples, the use case on a fake of the printer's store, and the Moonraker adapter."""

import pytest

from app.control.application.temperature_history import read_temperature_history
from app.control.domain.errors import PrinterFailedError
from app.control.domain.temperature_history import create_sample, list_ages, pick_value
from app.control.interface.moonraker_temperature_readings import MoonrakerTemperatureReadings
from tests.route_fakes import FakeMoonraker

STORE = {
    "extruder": {"temperatures": [200.0, 201.0, 202.0], "targets": [205.0, 205.0, 205.0]},
    "heater_bed": {"temperatures": [60.0, 61.0, 62.0], "targets": [60.0, 60.0, 60.0]},
}


class FakeTemperatureReadings:
    def __init__(self, store: dict) -> None:
        self.store = store

    async def read_store(self) -> dict:
        return self.store


def test_a_value_is_picked_by_its_age_and_an_age_beyond_the_series_gives_the_fallback():
    assert pick_value([1.0, 2.0, 3.0], 0) == 3.0
    assert pick_value([1.0, 2.0, 3.0], 2) == 1.0
    assert pick_value([1.0], 4) == 0.0


def test_the_ages_run_from_old_to_new_and_stop_at_the_stored_samples():
    assert list_ages(STORE, 10, 1) == [2, 1, 0]
    assert list_ages({}, 10, 1) == []


def test_a_heater_without_a_series_reads_zero():
    assert create_sample({"extruder": STORE["extruder"]}, 0) == {
        "age_seconds": 0,
        "hotend_actual": 202.0,
        "hotend_target": 205.0,
        "bed_actual": 0.0,
        "bed_target": 0.0,
    }


async def test_the_history_holds_one_sample_for_each_age_in_the_window():
    history = await read_temperature_history(FakeTemperatureReadings(STORE), 2, 2)
    assert [sample["age_seconds"] for sample in history["samples"]] == [2, 0]


async def test_the_readings_are_the_temperature_store_of_moonraker():
    moonraker = FakeMoonraker({"/server/temperature_store": STORE})
    assert await MoonrakerTemperatureReadings(moonraker).read_store() == STORE


async def test_a_store_that_cannot_be_read_is_a_bad_gateway_with_the_text_of_the_failure():
    moonraker = FakeMoonraker({"/server/temperature_store": RuntimeError("offline")})
    with pytest.raises(PrinterFailedError) as failure:
        await MoonrakerTemperatureReadings(moonraker).read_store()
    assert (failure.value.status_code, failure.value.text) == (502, "offline")
