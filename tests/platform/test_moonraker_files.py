from types import SimpleNamespace

import httpx
import pytest

from app.platform.moonraker.client import MoonrakerClient

SETTINGS = SimpleNamespace(moonraker_url="http://printer", moonraker_ws="ws://printer/websocket")


def build_client(handler: httpx.MockTransport) -> MoonrakerClient:
    return MoonrakerClient(
        app_settings=SETTINGS,
        http_client_factory=lambda: httpx.AsyncClient(transport=handler),
    )


async def test_a_file_is_downloaded_from_its_encoded_url_under_the_gcodes_root() -> None:
    requested: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requested.append(request)
        return httpx.Response(200, content=b"G28\n")

    client = build_client(httpx.MockTransport(answer))
    assert await client.download_file("sub folder/a b.gcode") == b"G28\n"
    assert str(requested[0].url) == "http://printer/server/files/gcodes/sub%20folder/a%20b.gcode"


async def test_a_file_name_that_leaves_the_root_is_converted_before_the_request_is_sent() -> None:
    requested: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requested.append(request)
        return httpx.Response(200, content=b"x")

    client = build_client(httpx.MockTransport(answer))
    await client.download_file("../secret.cfg")
    assert str(requested[0].url) == "http://printer/server/files/gcodes/secret.cfg"


async def test_a_failing_download_raises_the_status_error() -> None:
    client = build_client(httpx.MockTransport(lambda request: httpx.Response(404)))
    with pytest.raises(httpx.HTTPStatusError):
        await client.download_file("gone.gcode")


async def test_a_log_is_downloaded_from_the_logs_root_with_the_log_extension() -> None:
    requested: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requested.append(request)
        return httpx.Response(200, content=b"log text")

    client = build_client(httpx.MockTransport(answer))
    assert await client.download_log("klippy") == b"log text"
    assert str(requested[0].url) == "http://printer/server/files/logs/klippy.log"


async def test_a_partial_download_sends_the_range_header_and_accepts_both_ok_and_partial_content() -> None:
    ranges: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        ranges.append(request.headers["Range"])
        return httpx.Response(206 if len(ranges) == 1 else 200, content=b"head")

    client = build_client(httpx.MockTransport(answer))
    assert await client.download_file_partial("a.gcode", size=10) == b"head"
    assert await client.download_file_partial("a.gcode") == b"head"
    assert ranges == ["bytes=0-9", "bytes=0-131071"]


async def test_a_partial_download_that_the_printer_refuses_raises() -> None:
    client = build_client(httpx.MockTransport(lambda request: httpx.Response(404)))
    with pytest.raises(httpx.HTTPStatusError):
        await client.download_file_partial("gone.gcode")


async def test_an_upload_sends_the_file_as_multipart_and_returns_the_answer_whole() -> None:
    requested: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requested.append(request)
        return httpx.Response(201, json={"item": {"path": "a.gcode"}})

    client = build_client(httpx.MockTransport(answer))
    assert await client.upload_file("a.gcode", b"G28 payload") == {"item": {"path": "a.gcode"}}
    request = requested[0]
    assert request.url.path == "/server/files/upload"
    assert request.headers["content-type"].startswith("multipart/form-data")
    assert b'filename="a.gcode"' in request.content
    assert b"G28 payload" in request.content


async def test_an_upload_can_send_an_open_file_without_reading_it_first(tmp_path) -> None:
    requested: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requested.append(request)
        return httpx.Response(201, json={"item": {"path": "big.gcode"}})

    source = tmp_path / "big.gcode"
    source.write_bytes(b"G28 streamed payload")
    client = build_client(httpx.MockTransport(answer))
    with source.open("rb") as stream:
        assert await client.upload_file("big.gcode", stream) == {"item": {"path": "big.gcode"}}
    assert b'filename="big.gcode"' in requested[0].content
    assert b"G28 streamed payload" in requested[0].content


async def test_a_failing_upload_raises_the_status_error() -> None:
    client = build_client(httpx.MockTransport(lambda request: httpx.Response(500)))
    with pytest.raises(httpx.HTTPStatusError):
        await client.upload_file("a.gcode", b"x")


async def test_the_file_list_is_read_from_a_plain_list_and_from_a_files_object() -> None:
    plain = build_client(httpx.MockTransport(lambda request: httpx.Response(200, json={"result": [{"path": "a"}]})))
    wrapped = build_client(
        httpx.MockTransport(lambda request: httpx.Response(200, json={"result": {"files": [{"path": "b"}]}}))
    )
    empty = build_client(httpx.MockTransport(lambda request: httpx.Response(200, json={"result": {}})))
    assert await plain.get_files() == [{"path": "a"}]
    assert await wrapped.get_files() == [{"path": "b"}]
    assert await empty.get_files() == []
