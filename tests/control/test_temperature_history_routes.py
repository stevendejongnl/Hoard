import pytest
from httpx import AsyncClient

from tests.route_fakes import FakeMoonraker, install_fakes


def create_store(sample_count: int) -> dict:
    """One sample per second like Moonraker, the newest last; the value of each sample is its age in seconds."""
    ages = [sample_count - 1 - index for index in range(sample_count)]
    return {
        "extruder": {
            "temperatures": [200.0 + age for age in ages],
            "targets": [205.0] * sample_count,
            "powers": [0.5] * sample_count,
        },
        "heater_bed": {"temperatures": [60.0 + age for age in ages], "targets": [60.0] * sample_count},
    }


def printer_with(store: dict | Exception) -> FakeMoonraker:
    return FakeMoonraker({"/server/temperature_store": store})


@pytest.mark.asyncio
async def test_history_lists_samples_oldest_first_with_their_age(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=printer_with(create_store(61)))
    response = await client.get("/api/temperatures/history?seconds=60&interval=20")
    assert response.status_code == 200
    ages = [sample["age_seconds"] for sample in response.json()["samples"]]
    assert ages == [60, 40, 20, 0]


@pytest.mark.asyncio
async def test_history_sample_carries_actual_and_target_temperatures(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=printer_with(create_store(11)))
    response = await client.get("/api/temperatures/history?seconds=10&interval=10")
    assert response.json()["samples"][0] == {
        "age_seconds": 10,
        "hotend_actual": 210.0,
        "hotend_target": 205.0,
        "bed_actual": 70.0,
        "bed_target": 60.0,
    }


@pytest.mark.asyncio
async def test_history_leaves_out_samples_older_than_the_requested_window(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=printer_with(create_store(100)))
    response = await client.get("/api/temperatures/history?seconds=30&interval=10")
    ages = [sample["age_seconds"] for sample in response.json()["samples"]]
    assert max(ages) == 30


@pytest.mark.asyncio
async def test_history_is_empty_when_the_printer_has_no_heaters_in_the_store(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=printer_with({}))
    response = await client.get("/api/temperatures/history")
    assert response.json() == {"samples": []}


@pytest.mark.asyncio
async def test_history_defaults_to_ten_minutes_every_five_seconds(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=printer_with(create_store(1200)))
    samples = (await client.get("/api/temperatures/history")).json()["samples"]
    assert len(samples) == 121
    assert samples[0]["age_seconds"] == 600


@pytest.mark.asyncio
async def test_history_reports_a_bad_gateway_when_moonraker_fails(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=printer_with(RuntimeError("offline")))
    response = await client.get("/api/temperatures/history")
    assert (response.status_code, response.json()["detail"]) == (502, "offline")


@pytest.mark.asyncio
async def test_history_rejects_a_window_that_is_not_positive(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=printer_with(create_store(10)))
    response = await client.get("/api/temperatures/history?seconds=0")
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_history_keeps_the_newest_sample_when_the_window_is_not_a_multiple_of_the_interval(
    client: AsyncClient, provider_overrides
):
    install_fakes(provider_overrides, moonraker=printer_with(create_store(61)))
    response = await client.get("/api/temperatures/history?seconds=10&interval=3")
    ages = [sample["age_seconds"] for sample in response.json()["samples"]]
    assert ages == [9, 6, 3, 0]
