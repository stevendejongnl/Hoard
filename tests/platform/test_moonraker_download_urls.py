import httpx

from app.platform.moonraker.client import MoonrakerClient
from tests.settings_fakes import isolated_settings


def recording_client(requested: list[httpx.Request]) -> MoonrakerClient:
    def answer(request: httpx.Request) -> httpx.Response:
        requested.append(request)
        return httpx.Response(200, content=b"data")

    return MoonrakerClient(
        isolated_settings(), http_client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(answer))
    )


async def test_a_hash_in_a_file_name_stays_in_the_path() -> None:
    requested: list[httpx.Request] = []
    await recording_client(requested).download_file("a b#1.gcode")
    assert requested[0].url.raw_path == b"/server/files/gcodes/a%20b%231.gcode"


async def test_a_question_mark_in_a_file_name_stays_in_the_path() -> None:
    requested: list[httpx.Request] = []
    await recording_client(requested).download_file_partial("x?y.gcode")
    assert requested[0].url.raw_path == b"/server/files/gcodes/x%3Fy.gcode"


async def test_a_sub_folder_keeps_its_slash() -> None:
    requested: list[httpx.Request] = []
    await recording_client(requested).download_file("folder/part.gcode")
    assert requested[0].url.raw_path == b"/server/files/gcodes/folder/part.gcode"


async def test_a_file_name_that_climbs_out_of_the_gcodes_folder_is_converted_to_stay_inside() -> None:
    requested: list[httpx.Request] = []
    await recording_client(requested).download_file("../../etc/x")
    assert requested[0].url.raw_path == b"/server/files/gcodes/etc/x"


async def test_a_log_name_is_encoded_and_cannot_climb() -> None:
    requested: list[httpx.Request] = []
    client = recording_client(requested)
    await client.download_log("klippy#1")
    assert requested[0].url.raw_path == b"/server/files/logs/klippy%231.log"
    await client.download_log("../x")
    assert requested[1].url.raw_path == b"/server/files/logs/x.log"
