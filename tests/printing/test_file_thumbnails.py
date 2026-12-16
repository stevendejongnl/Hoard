import httpx
import pytest
from httpx import AsyncClient

from app.printing.domain.thumbnail import CachedThumbnail
from app.printing.infrastructure.thumbnail_cache import ThumbnailCache
from app.printing.interface.dependencies import provide_thumbnail_cache
from app.routes.dependencies import provide_printer_client_factory
from tests.route_fakes import FakeMoonraker, install_fakes, override_provider, printer_files_client_factory

PNG = b"\x89PNG\r\n\x1a\nfake-png"
JPEG = b"\xff\xd8\xfffake-jpeg"


@pytest.fixture(autouse=True)
async def an_empty_thumbnail_cache(client: AsyncClient):
    await client.delete("/api/files/thumbnail/cache")


def moonraker_with_thumbnail_path(relative_path: str) -> FakeMoonraker:
    moonraker = FakeMoonraker()
    moonraker.metadata = {"thumbnails": [{"width": 1, "height": 1, "relative_path": relative_path}]}
    return moonraker


async def test_a_thumbnail_file_of_the_printer_is_fetched_without_the_gcodes_prefix(
    client: AsyncClient, provider_overrides
):
    install_fakes(provider_overrides, moonraker=moonraker_with_thumbnail_path(".thumbs/a.jpg"))
    served = {"/server/files/.thumbs/a.jpg": (JPEG, "image/jpeg")}
    override_provider(provider_overrides, provide_printer_client_factory, printer_files_client_factory(served))
    response = await client.get("/api/files/thumbnail?filename=a.gcode")
    assert (response.status_code, response.content) == (200, JPEG)
    assert response.headers["content-type"] == "image/jpeg"


async def test_the_gcode_thumbnail_downloads_the_thumbnail_file_of_the_printer(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=moonraker_with_thumbnail_path(".thumbs/a.png"))
    served = {"/server/files/gcodes/.thumbs/a.png": (PNG, "application/octet-stream")}
    override_provider(provider_overrides, provide_printer_client_factory, printer_files_client_factory(served))
    response = await client.get("/api/files/thumbnail/from-gcode?filename=a.gcode")
    assert (response.status_code, response.content) == (200, PNG)
    assert response.headers["content-type"] == "image/png"


async def test_a_thumbnail_cache_forgets_what_is_older_than_an_hour():
    now = [0.0]
    cache = ThumbnailCache(clock=lambda: now[0])
    cache.store("a.gcode", PNG)
    cache.store("none.gcode", None)
    assert cache.find("a.gcode") == CachedThumbnail(PNG)
    assert cache.find("none.gcode") == CachedThumbnail(None)
    assert cache.find("other.gcode") is None
    now[0] = 3601.0
    assert cache.find("a.gcode") is None


def refusing_client_factory():
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("The printer does not answer", request=request)

    return lambda **options: httpx.AsyncClient(transport=httpx.MockTransport(refuse), **options)


async def test_a_printer_that_fails_does_not_cache_the_gcode_thumbnail_as_missing(
    client: AsyncClient, provider_overrides
):
    cache = ThumbnailCache()
    override_provider(provider_overrides, provide_thumbnail_cache, cache)
    moonraker = moonraker_with_thumbnail_path(".thumbs/a.png")
    moonraker.failure = httpx.ConnectError("The printer restarts")
    install_fakes(provider_overrides, moonraker=moonraker)
    await client.get("/api/files/thumbnail/from-gcode?filename=a.gcode")
    assert cache.find("a.gcode") is None
    moonraker.failure = None
    served = {"/server/files/gcodes/.thumbs/a.png": (PNG, "image/png")}
    override_provider(provider_overrides, provide_printer_client_factory, printer_files_client_factory(served))
    assert (await client.get("/api/files/thumbnail/from-gcode?filename=a.gcode")).content == PNG


async def test_a_thumbnail_download_that_cannot_connect_is_not_cached_as_missing(
    client: AsyncClient, provider_overrides
):
    cache = ThumbnailCache()
    override_provider(provider_overrides, provide_thumbnail_cache, cache)
    install_fakes(provider_overrides, moonraker=moonraker_with_thumbnail_path(".thumbs/a.jpg"))
    override_provider(provider_overrides, provide_printer_client_factory, refusing_client_factory())
    await client.get("/api/files/thumbnail?filename=a.gcode")
    assert cache.find("a.gcode") is None


async def test_a_thumbnail_cache_keeps_at_most_the_given_number_of_entries():
    cache = ThumbnailCache(clock=lambda: 0.0, max_entries=2)
    for name in ("a.gcode", "b.gcode", "c.gcode"):
        cache.store(name, PNG)
    assert [cache.find(name) is not None for name in ("a.gcode", "b.gcode", "c.gcode")] == [False, True, True]


async def test_a_thumbnail_cache_drops_expired_entries_when_it_stores():
    now = [0.0]
    cache = ThumbnailCache(clock=lambda: now[0], max_entries=10)
    cache.store("old.gcode", PNG)
    now[0] = 3601.0
    cache.store("new.gcode", PNG)
    assert cache.size() == 1
