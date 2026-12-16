import asyncio

import pytest
from httpx import AsyncClient

from app.printing.domain.upload_limits import UploadLimits
from app.printing.interface.dependencies import provide_chunk_directory, provide_upload_limits
from tests.route_fakes import FakeMoonraker, install_fakes, override_provider

UPLOAD_ID = "upload-0001"
MEGABYTE = 1024 * 1024


def chunk_form(index: int, total: int, filename: str = "part.gcode", upload_id: str = UPLOAD_ID) -> dict:
    return {"upload_id": upload_id, "filename": filename, "chunk_index": str(index), "total_chunks": str(total)}


async def send_chunk(client: AsyncClient, content: bytes, **form) -> object:
    return await client.post("/api/files/chunks/upload", files={"file": ("blob", content)}, data=chunk_form(**form))


def limits(total_bytes: int = 0, chunk_bytes: int = 8, max_chunk_bytes: int = 8, max_chunks: int = 50) -> UploadLimits:
    return UploadLimits(
        total_bytes=total_bytes, chunk_bytes=chunk_bytes, max_chunk_bytes=max_chunk_bytes, max_chunks=max_chunks
    )


@pytest.fixture
def chunk_directory(tmp_path):
    return tmp_path / "chunks"


@pytest.fixture(autouse=True)
def small_limits_and_a_private_directory(provider_overrides, chunk_directory):
    override_provider(provider_overrides, provide_chunk_directory, chunk_directory)
    override_provider(provider_overrides, provide_upload_limits, limits())


async def test_a_partial_upload_reports_how_many_chunks_arrived(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=FakeMoonraker())
    response = await send_chunk(client, b"one", index=0, total=3)
    assert (response.status_code, response.json()) == (200, {"status": "partial", "received": 1, "total": 3})


async def test_the_last_chunk_assembles_the_file_in_order_and_sends_it_to_the_printer(
    client: AsyncClient, provider_overrides, chunk_directory
):
    moonraker = FakeMoonraker()
    install_fakes(provider_overrides, moonraker=moonraker)
    await send_chunk(client, b"BBB", index=1, total=2)
    response = await send_chunk(client, b"AAA", index=0, total=2)
    assert response.json() == {
        "status": "complete",
        "filename": "part.gcode",
        "result": {"item": {"path": "part.gcode"}},
    }
    assert moonraker.uploaded == [("part.gcode", b"AAABBB")]
    assert not (chunk_directory / UPLOAD_ID).exists()


async def test_chunks_of_an_earlier_larger_upload_are_not_part_of_the_file(client: AsyncClient, provider_overrides):
    moonraker = FakeMoonraker()
    install_fakes(provider_overrides, moonraker=moonraker)
    await send_chunk(client, b"STALE", index=2, total=3)
    await send_chunk(client, b"BBB", index=1, total=2)
    await send_chunk(client, b"AAA", index=0, total=2)
    assert moonraker.uploaded == [("part.gcode", b"AAABBB")]


class SlowMoonraker(FakeMoonraker):
    async def upload_file(self, filename: str, content: bytes):
        await asyncio.sleep(0.05)
        return await super().upload_file(filename, content)


async def test_two_final_chunks_arriving_together_upload_the_file_once(client: AsyncClient, provider_overrides):
    moonraker = SlowMoonraker()
    install_fakes(provider_overrides, moonraker=moonraker)
    await send_chunk(client, b"AAA", index=0, total=2)
    await asyncio.gather(send_chunk(client, b"BBB", index=1, total=2), send_chunk(client, b"BBB", index=1, total=2))
    assert moonraker.uploaded == [("part.gcode", b"AAABBB")]


async def test_a_failing_printer_is_a_502_and_the_chunks_are_removed(
    client: AsyncClient, provider_overrides, chunk_directory
):
    moonraker = FakeMoonraker()
    moonraker.failure = RuntimeError("no space")
    install_fakes(provider_overrides, moonraker=moonraker)
    response = await send_chunk(client, b"AAA", index=0, total=1)
    assert (response.status_code, response.json()["detail"]) == (
        502,
        "The printer did not accept the assembled upload. Try again.",
    )
    assert not (chunk_directory / UPLOAD_ID).exists()


@pytest.mark.parametrize("filename", ["../part.gcode", ".hidden.gcode", "a\\b.gcode", "dir/part.gcode"])
async def test_a_filename_with_a_path_or_a_leading_dot_is_a_400(client: AsyncClient, filename):
    response = await send_chunk(client, b"x", index=0, total=1, filename=filename)
    assert (response.status_code, response.json()["detail"]) == (400, "Invalid filename")


async def test_only_gcode_files_are_accepted(client: AsyncClient):
    response = await send_chunk(client, b"x", index=0, total=1, filename="part.stl")
    assert (response.status_code, response.json()["detail"]) == (400, "Only .gcode and .g files are allowed")


async def test_a_file_that_ends_in_dot_g_is_accepted_like_in_the_file_browser(client: AsyncClient, provider_overrides):
    moonraker = FakeMoonraker()
    install_fakes(provider_overrides, moonraker=moonraker)
    response = await send_chunk(client, b"x", index=0, total=1, filename="part.g")
    assert (response.status_code, moonraker.uploaded) == (200, [("part.g", b"x")])


@pytest.mark.parametrize("total", [0, 51])
async def test_the_number_of_chunks_must_be_between_one_and_the_ceiling(client: AsyncClient, total):
    response = await send_chunk(client, b"x", index=0, total=total)
    assert (response.status_code, response.json()["detail"]) == (400, "total_chunks must be 1-50")


async def test_with_no_limit_more_than_fifty_chunks_are_accepted(client: AsyncClient, provider_overrides):
    override_provider(provider_overrides, provide_upload_limits, limits(max_chunks=2048))
    response = await send_chunk(client, b"x", index=0, total=51)
    assert (response.status_code, response.json()) == (200, {"status": "partial", "received": 1, "total": 51})


@pytest.mark.parametrize("index", [-1, 2])
async def test_the_chunk_index_must_be_inside_the_total(client: AsyncClient, index):
    response = await send_chunk(client, b"x", index=index, total=2)
    assert (response.status_code, response.json()["detail"]) == (400, "chunk_index out of range")


@pytest.mark.parametrize("upload_id", ["short", "has space in it", "x" * 65])
async def test_an_upload_id_of_the_wrong_shape_is_a_400(client: AsyncClient, upload_id):
    response = await send_chunk(client, b"x", index=0, total=2, upload_id=upload_id)
    assert (response.status_code, response.json()["detail"]) == (400, "Invalid upload_id")


async def test_an_oversized_chunk_is_a_413_and_removes_the_upload(client: AsyncClient, chunk_directory):
    response = await send_chunk(client, b"x" * 9, index=0, total=2)
    assert response.status_code == 413
    assert not (chunk_directory / UPLOAD_ID).exists()


async def test_cancelling_removes_the_received_chunks(client: AsyncClient, chunk_directory):
    await send_chunk(client, b"x", index=0, total=2)
    response = await client.delete(f"/api/files/chunks/cancel/{UPLOAD_ID}")
    assert response.json() == {"cancelled": UPLOAD_ID}
    assert not (chunk_directory / UPLOAD_ID).exists()


async def test_cancelling_with_an_invalid_id_is_a_400(client: AsyncClient):
    assert (await client.delete("/api/files/chunks/cancel/bad id!!")).status_code in (400, 404)


async def test_a_chunk_up_to_the_largest_size_is_kept(client: AsyncClient):
    response = await send_chunk(client, b"x" * 8, index=0, total=2)
    assert response.status_code == 200


async def test_the_sum_of_the_chunks_above_the_limit_is_a_413_that_names_the_limit_and_removes_the_upload(
    client: AsyncClient, provider_overrides, chunk_directory
):
    override_provider(
        provider_overrides,
        provide_upload_limits,
        limits(total_bytes=2 * MEGABYTE, chunk_bytes=2 * MEGABYTE, max_chunk_bytes=3 * MEGABYTE),
    )
    await send_chunk(client, b"a" * (MEGABYTE + 1), index=0, total=3)
    response = await send_chunk(client, b"b" * (MEGABYTE + 1), index=1, total=3)
    assert (response.status_code, response.json()["detail"]) == (413, "Upload exceeds the limit of 2 MB")
    assert not (chunk_directory / UPLOAD_ID).exists()


async def test_a_total_exactly_at_the_limit_is_accepted(client: AsyncClient, provider_overrides):
    moonraker = FakeMoonraker()
    install_fakes(provider_overrides, moonraker=moonraker)
    override_provider(provider_overrides, provide_upload_limits, limits(total_bytes=6))
    await send_chunk(client, b"AAA", index=0, total=2)
    response = await send_chunk(client, b"BBB", index=1, total=2)
    assert response.json()["status"] == "complete"


async def test_with_no_limit_any_total_is_accepted(client: AsyncClient, provider_overrides):
    moonraker = FakeMoonraker()
    install_fakes(provider_overrides, moonraker=moonraker)
    await send_chunk(client, b"A" * 8, index=0, total=3)
    await send_chunk(client, b"B" * 8, index=1, total=3)
    response = await send_chunk(client, b"C" * 8, index=2, total=3)
    assert response.json()["status"] == "complete"


class StreamCheckingMoonraker(FakeMoonraker):
    """Takes only an open file, as the route must not read the whole upload into memory."""

    def __init__(self) -> None:
        super().__init__()
        self.received_a_stream = False

    async def upload_file(self, filename: str, content):
        self.received_a_stream = hasattr(content, "read")
        return await super().upload_file(filename, content)


async def test_the_assembled_file_goes_to_the_printer_as_a_stream(client: AsyncClient, provider_overrides):
    moonraker = StreamCheckingMoonraker()
    install_fakes(provider_overrides, moonraker=moonraker)
    await send_chunk(client, b"AAA", index=0, total=2)
    await send_chunk(client, b"BBB", index=1, total=2)
    assert moonraker.received_a_stream
    assert moonraker.uploaded == [("part.gcode", b"AAABBB")]
