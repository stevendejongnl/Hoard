from app.platform.moonraker.client import MoonrakerClient
from tests.settings_fakes import isolated_settings


def test_the_client_names_the_address_of_the_printer():
    client = MoonrakerClient(app_settings=isolated_settings(moonraker_url="http://printer.test:7125"))
    assert client.base_url == "http://printer.test:7125"
