from httpx import AsyncClient

from app.platform.moonraker.client import MoonrakerClient
from tests.route_fakes import FakeInflux, install_fakes
from tests.settings_fakes import isolated_settings

CLOSED_ADDRESS = "http://127.0.0.1:1"


async def test_the_history_says_the_printer_cannot_be_reached_and_not_that_there_are_no_prints(
    client: AsyncClient, provider_overrides
):
    unreachable = MoonrakerClient(app_settings=isolated_settings(moonraker_url=CLOSED_ADDRESS))
    install_fakes(provider_overrides, moonraker=unreachable, influx=FakeInflux())
    response = await client.get("/api/history")
    assert response.status_code == 502
    assert "printer cannot be reached" in response.json()["detail"]
