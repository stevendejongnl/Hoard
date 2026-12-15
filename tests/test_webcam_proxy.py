import httpx
from httpx import AsyncClient

from app.mjpeg_relay import RELAY_CONTENT_TYPE, format_part
from app.routes.dependencies import provide_frame_rates, provide_printer_client_factory
from tests.route_fakes import FakeMoonraker, install_fakes, override_provider

FRAME = b"\xff\xd8frame"


def moonraker_with_camera() -> FakeMoonraker:
    camera = {"stream_url": "http://camera.test/stream", "snapshot_url": "http://camera.test/snapshot"}
    return FakeMoonraker({"/server/webcams/list": {"webcams": [camera]}})


def camera_client_factory(responses: dict[str, httpx.Response]):
    def respond(request: httpx.Request) -> httpx.Response:
        return responses[request.url.path]

    return lambda **options: httpx.AsyncClient(transport=httpx.MockTransport(respond), **options)


class RecordingFrameRates:
    def __init__(self) -> None:
        self.noted: list[int] = []

    def note_frame(self, index: int) -> None:
        self.noted.append(index)


async def test_a_snapshot_is_relayed_without_caching(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=moonraker_with_camera())
    snapshot = httpx.Response(200, content=FRAME, headers={"content-type": "image/png"})
    override_provider(
        provider_overrides, provide_printer_client_factory, camera_client_factory({"/snapshot": snapshot})
    )
    response = await client.get("/api/webcams/0/snapshot")
    assert (response.status_code, response.content) == (200, FRAME)
    assert response.headers["content-type"] == "image/png"
    assert response.headers["cache-control"] == "no-store"


async def test_a_stream_is_relayed_as_whole_frames(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=moonraker_with_camera())
    upstream = b"--cam\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n%b\r\n" % (len(FRAME), FRAME)
    stream = httpx.Response(200, content=upstream)
    override_provider(provider_overrides, provide_printer_client_factory, camera_client_factory({"/stream": stream}))
    override_provider(provider_overrides, provide_frame_rates, RecordingFrameRates())
    response = await client.get("/api/webcams/0/stream")
    assert response.headers["content-type"] == RELAY_CONTENT_TYPE
    assert response.content == format_part(FRAME)


async def test_every_frame_of_a_stream_is_counted_for_its_camera(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=moonraker_with_camera())
    part = b"--cam\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n%b\r\n" % (len(FRAME), FRAME)
    stream = httpx.Response(200, content=part * 3)
    override_provider(provider_overrides, provide_printer_client_factory, camera_client_factory({"/stream": stream}))
    rates = RecordingFrameRates()
    override_provider(provider_overrides, provide_frame_rates, rates)
    await client.get("/api/webcams/0/stream")
    assert rates.noted == [0, 0, 0]


def recording_client_factory(respond, created: list[httpx.AsyncClient]):
    def create(**options) -> httpx.AsyncClient:
        client = httpx.AsyncClient(transport=httpx.MockTransport(respond), **options)
        created.append(client)
        return client

    return create


def refuse_connection(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("camera is down", request=request)


async def test_a_stream_that_cannot_connect_closes_its_client(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=moonraker_with_camera())
    created: list[httpx.AsyncClient] = []
    override_provider(
        provider_overrides, provide_printer_client_factory, recording_client_factory(refuse_connection, created)
    )
    response = await client.get("/api/webcams/0/stream")
    assert response.status_code == 502
    assert [camera.is_closed for camera in created] == [True]


async def test_a_stream_that_the_camera_refuses_is_a_502_and_closes_its_client(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=moonraker_with_camera())
    created: list[httpx.AsyncClient] = []
    broken = recording_client_factory(lambda request: httpx.Response(500, content=b"broken"), created)
    override_provider(provider_overrides, provide_printer_client_factory, broken)
    response = await client.get("/api/webcams/0/stream")
    assert response.status_code == 502
    assert [camera.is_closed for camera in created] == [True]


async def test_a_snapshot_that_the_camera_refuses_is_a_502_and_not_an_image(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=moonraker_with_camera())
    broken = httpx.Response(500, content=b"broken", headers={"content-type": "text/plain"})
    override_provider(provider_overrides, provide_printer_client_factory, camera_client_factory({"/snapshot": broken}))
    response = await client.get("/api/webcams/0/snapshot")
    assert response.status_code == 502
    assert b"broken" not in response.content


async def test_a_stream_that_has_ended_closes_its_client(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=moonraker_with_camera())
    created: list[httpx.AsyncClient] = []
    part = b"--cam\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n%b\r\n" % (len(FRAME), FRAME)
    served = recording_client_factory(lambda request: httpx.Response(200, content=part), created)
    override_provider(provider_overrides, provide_printer_client_factory, served)
    override_provider(provider_overrides, provide_frame_rates, RecordingFrameRates())
    response = await client.get("/api/webcams/0/stream")
    assert response.content == format_part(FRAME)
    assert [camera.is_closed for camera in created] == [True]
