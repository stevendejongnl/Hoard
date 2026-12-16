import httpx
import pytest
from httpx import AsyncClient

from app.file_names import EmptyFileNameError, convert_file_name
from app.platform.moonraker.client import MoonrakerClient
from tests.route_fakes import install_fakes
from tests.settings_fakes import isolated_settings


@pytest.mark.parametrize(
    ("name", "converted"),
    [
        ("a.gcode", "a.gcode"),
        ("folder/part.gcode", "folder/part.gcode"),
        ("./a.gcode", "a.gcode"),
        ("folder/./part.gcode", "folder/part.gcode"),
        ("../../etc/x", "etc/x"),
        ("folder/../part.gcode", "folder/part.gcode"),
        ("/abs/part.gcode", "abs/part.gcode"),
        ("folder//part.gcode", "folder/part.gcode"),
        ("folder\\part.gcode", "folder/part.gcode"),
        ("..\\..\\x.gcode", "x.gcode"),
        ("\\\\share\\x.gcode", "share/x.gcode"),
        ("a b#1.gcode", "a b#1.gcode"),
        ("...", "..."),
    ],
)
def test_a_name_is_converted_to_a_relative_path_inside_its_root(name: str, converted: str) -> None:
    assert convert_file_name(name) == converted


@pytest.mark.parametrize("name", ["", ".", "..", "/", "//", "\\", "../..", "./", "/../"])
def test_a_name_without_a_usable_part_is_refused_with_the_empty_message(name: str) -> None:
    with pytest.raises(EmptyFileNameError, match="The file name is empty after conversion"):
        convert_file_name(name)


def test_a_converted_name_is_a_value_error() -> None:
    assert issubclass(EmptyFileNameError, ValueError)


def recording_client(requested: list[httpx.Request]) -> MoonrakerClient:
    def answer(request: httpx.Request) -> httpx.Response:
        requested.append(request)
        return httpx.Response(200, content=b"data")

    return MoonrakerClient(
        isolated_settings(), http_client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(answer))
    )


async def test_a_download_of_a_climbing_name_asks_for_the_converted_path() -> None:
    requested: list[httpx.Request] = []
    await recording_client(requested).download_file("../../etc/x")
    assert requested[0].url.raw_path == b"/server/files/gcodes/etc/x"


async def test_a_partial_download_of_a_backslash_name_asks_for_the_converted_path() -> None:
    requested: list[httpx.Request] = []
    await recording_client(requested).download_file_partial("..\\a\\b.gcode")
    assert requested[0].url.raw_path == b"/server/files/gcodes/a/b.gcode"


async def test_a_log_name_is_converted_before_the_extension_is_added() -> None:
    requested: list[httpx.Request] = []
    await recording_client(requested).download_log("../x")
    assert requested[0].url.raw_path == b"/server/files/logs/x.log"


async def test_an_empty_name_sends_no_request() -> None:
    requested: list[httpx.Request] = []
    with pytest.raises(EmptyFileNameError):
        await recording_client(requested).download_file("..")
    assert requested == []


async def test_the_gcode_thumbnail_of_an_empty_name_is_a_400(client: AsyncClient, provider_overrides) -> None:
    requested: list[httpx.Request] = []
    install_fakes(provider_overrides, moonraker=recording_client(requested))
    response = await client.get("/api/files/thumbnail/from-gcode", params={"filename": ".."})
    assert (response.status_code, response.json()["detail"]) == (400, "The file name is empty after conversion")
