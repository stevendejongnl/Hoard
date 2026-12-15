import pytest
from httpx import AsyncClient

from tests.route_fakes import FakeInflux, FakeMoonraker, install_fakes


@pytest.mark.parametrize("query", ["limit=0", "limit=-1", "limit=201", "limit=1000000", "offset=-1"])
async def test_a_history_page_outside_the_bounds_is_refused_before_the_printer_is_asked(
    client: AsyncClient, provider_overrides, query: str
):
    moonraker = FakeMoonraker({"/server/history/list": {"jobs": []}, "/server/history/totals": {"job_totals": {}}})
    install_fakes(provider_overrides, moonraker=moonraker, influx=FakeInflux())
    response = await client.get(f"/api/history?{query}")
    assert response.status_code == 422
    assert moonraker.asked == []


async def test_the_largest_history_page_is_accepted(client: AsyncClient, provider_overrides):
    moonraker = FakeMoonraker({"/server/history/list": {"jobs": []}, "/server/history/totals": {"job_totals": {}}})
    install_fakes(provider_overrides, moonraker=moonraker, influx=FakeInflux())
    assert (await client.get("/api/history?limit=200&offset=0")).status_code == 200
