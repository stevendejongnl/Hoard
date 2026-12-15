from httpx import AsyncClient

from app.config import settings
from app.routes.dependencies import provide_frame_rates
from tests.route_fakes import FakeMoonraker, install_fakes, override_provider

CLOSED_ADDRESS = "http://127.0.0.1:1"


def moonraker_with_webcams(*webcams: dict) -> FakeMoonraker:
    return FakeMoonraker({"/server/webcams/list": {"webcams": list(webcams)}})


async def test_the_webcams_are_listed_with_proxied_urls(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "moonraker_url", CLOSED_ADDRESS)
    camera = {"name": "nozzle", "stream_url": "/webcam/?action=stream", "snapshot_url": "/webcam/?action=snapshot"}
    install_fakes(monkeypatch, moonraker=moonraker_with_webcams(camera, {"name": "side"}))
    body = (await client.get("/api/webcams")).json()
    assert body == [
        {
            "name": "nozzle",
            "stream_url": "/api/webcams/0/stream",
            "snapshot_url": "/api/webcams/0/snapshot",
            "measured_fps": None,
        },
        {
            "name": "side",
            "stream_url": "/api/webcams/1/stream",
            "snapshot_url": "/api/webcams/1/snapshot",
            "measured_fps": None,
        },
    ]


async def test_the_webcam_list_is_a_502_when_the_printer_fails(client: AsyncClient, monkeypatch):
    install_fakes(monkeypatch, moonraker=FakeMoonraker({"/server/webcams/list": RuntimeError("down")}))
    response = await client.get("/api/webcams")
    assert (response.status_code, response.json()["detail"]) == (502, "down")


async def test_a_webcam_that_does_not_exist_is_a_404(client: AsyncClient, monkeypatch):
    install_fakes(monkeypatch, moonraker=moonraker_with_webcams({"name": "a"}))
    assert (await client.get("/api/webcams/5/snapshot")).status_code == 404
    assert (await client.get("/api/webcams/5/stream")).status_code == 404


async def test_a_negative_webcam_index_is_a_404_and_not_the_last_camera(client: AsyncClient, monkeypatch):
    camera = {"name": "a", "stream_url": "http://camera.test/s", "snapshot_url": "http://camera.test/p"}
    install_fakes(monkeypatch, moonraker=moonraker_with_webcams(camera, {**camera, "name": "b"}))
    assert (await client.get("/api/webcams/-1/snapshot")).status_code == 404
    assert (await client.get("/api/webcams/-1/stream")).status_code == 404


async def test_an_index_error_inside_the_printer_code_is_a_502_and_not_a_404(client: AsyncClient, monkeypatch):
    install_fakes(monkeypatch, moonraker=FakeMoonraker({"/server/webcams/list": IndexError("inside")}))
    response = await client.get("/api/webcams/0/snapshot")
    assert (response.status_code, response.json()["detail"]) == (502, "inside")


async def test_a_webcam_without_urls_is_a_404(client: AsyncClient, monkeypatch):
    install_fakes(monkeypatch, moonraker=moonraker_with_webcams({"name": "a"}))
    snapshot = await client.get("/api/webcams/0/snapshot")
    stream = await client.get("/api/webcams/0/stream")
    assert (snapshot.status_code, snapshot.json()["detail"]) == (404, "No snapshot URL configured for this webcam")
    assert (stream.status_code, stream.json()["detail"]) == (404, "No stream URL configured for this webcam")


async def test_a_webcam_that_cannot_be_reached_is_a_502(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "moonraker_url", CLOSED_ADDRESS)
    camera = {"stream_url": "/s", "snapshot_url": "/p"}
    install_fakes(monkeypatch, moonraker=moonraker_with_webcams(camera))
    assert (await client.get("/api/webcams/0/snapshot")).status_code == 502
    assert (await client.get("/api/webcams/0/stream")).status_code == 502


class FakeFrameRates:
    def __init__(self, measured: dict[int, float]) -> None:
        self._measured = measured

    def measured(self, index: int) -> float | None:
        return self._measured.get(index)


async def test_the_list_shows_the_rate_that_was_measured_for_each_camera_rounded_to_one_decimal(
    client: AsyncClient, monkeypatch
):
    install_fakes(monkeypatch, moonraker=moonraker_with_webcams({"name": "nozzle"}, {"name": "side"}))
    override_provider(monkeypatch, provide_frame_rates, FakeFrameRates({0: 12.4567}))
    body = (await client.get("/api/webcams")).json()
    assert [camera["measured_fps"] for camera in body] == [12.5, None]
