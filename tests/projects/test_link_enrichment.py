import pytest

from app.projects.application.link_enrichment import LinkEnrichment
from app.projects.infrastructure.in_memory_projects import InMemoryProjectRepository
from tests.projects.project_fakes import FakeLinkReader, FakeProjectCache

META = {"title": "Benchy", "description": None, "image_url": "http://image/b.png", "meta": None}


async def project_with_link(repository: InMemoryProjectRepository):
    project = await repository.create_project("Boat")
    link = await repository.add_project_link(project["id"], "https://example.com/b", None)
    return project, link


async def test_what_is_read_from_a_link_is_stored_and_its_image_becomes_the_cover():
    repository, cache = InMemoryProjectRepository(), FakeProjectCache()
    project, link = await project_with_link(repository)

    await LinkEnrichment(repository, cache, FakeLinkReader(META)).enrich_link(project["id"], link["id"], link["url"])

    stored = await repository.get_project(project["id"])
    assert stored is not None
    assert stored["cover_url"] == "http://image/b.png"
    assert stored["cover_link_id"] == link["id"]
    assert stored["links"][0]["meta"]["title"] == "Benchy"
    assert cache.invalidated == ["projects:list", f"project:{project['id']}"]


async def test_a_link_that_gives_nothing_changes_nothing_but_still_clears_the_cache():
    repository, cache = InMemoryProjectRepository(), FakeProjectCache()
    project, link = await project_with_link(repository)
    empty = {"title": None, "description": None, "image_url": None, "meta": None}

    await LinkEnrichment(repository, cache, FakeLinkReader(empty)).enrich_link(project["id"], link["id"], link["url"])

    stored = await repository.get_project(project["id"])
    assert stored is not None
    assert stored["cover_url"] is None
    assert cache.invalidated == ["projects:list", f"project:{project['id']}"]


async def test_an_existing_cover_stays_when_a_link_is_read():
    repository, cache = InMemoryProjectRepository(), FakeProjectCache()
    project, link = await project_with_link(repository)
    await repository.set_project_cover(project["id"], "http://mine/c.png", None)

    await LinkEnrichment(repository, cache, FakeLinkReader(META)).enrich_link(project["id"], link["id"], link["url"])

    stored = await repository.get_project(project["id"])
    assert stored is not None
    assert stored["cover_url"] == "http://mine/c.png"


async def test_a_failing_read_still_clears_the_cache_and_raises():
    repository, cache = InMemoryProjectRepository(), FakeProjectCache()
    project, link = await project_with_link(repository)
    enrichment = LinkEnrichment(repository, cache, FakeLinkReader(error=RuntimeError("down")))

    with pytest.raises(RuntimeError):
        await enrichment.enrich_link(project["id"], link["id"], link["url"])

    assert cache.invalidated == ["projects:list", f"project:{project['id']}"]


async def test_the_backfill_reads_every_link_that_was_never_read():
    repository, cache = InMemoryProjectRepository(), FakeProjectCache()
    _, first = await project_with_link(repository)
    _, second = await project_with_link(repository)
    reader = FakeLinkReader(META)

    await LinkEnrichment(repository, cache, reader).enrich_existing_links()
    await LinkEnrichment(repository, cache, reader).enrich_existing_links()

    assert reader.read == [first["url"], second["url"]]
