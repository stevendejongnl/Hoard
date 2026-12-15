from httpx import AsyncClient

from tests.route_fakes import install_settings


async def test_the_version_answer_carries_the_part_size_for_uploads(client: AsyncClient, provider_overrides) -> None:
    install_settings(provider_overrides, upload_chunk_megabytes=20)
    body = (await client.get("/api/version")).json()
    assert body["upload_chunk_megabytes"] == 20
    assert "version" in body


async def test_the_part_size_is_fifty_megabytes_by_default(client: AsyncClient, provider_overrides) -> None:
    install_settings(provider_overrides)
    assert (await client.get("/api/version")).json()["upload_chunk_megabytes"] == 50
