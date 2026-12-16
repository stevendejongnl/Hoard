import asyncio
from types import SimpleNamespace

from httpx import AsyncClient

from app.spools.interface.dependencies import provide_spool_price_recalculator
from tests.route_fakes import FakeInflux, FakeMoonraker, install_fakes, override_provider

SPOOL = {
    "brand": "Prusament",
    "material": "PLA",
    "color": "Orange",
    "color_hex": "#ff8800",
    "cost_per_gram": 0.03,
    "initial_weight_g": 1000,
    "current_weight_g": 900,
    "tag_id": "tag-1",
}


async def test_a_spool_is_created_listed_and_found_by_its_tag(client: AsyncClient):
    created = await client.post("/api/spools", json=SPOOL)
    assert created.status_code == 201
    spool = created.json()
    assert (spool["brand"], spool["tag_id"], spool["active"]) == ("Prusament", "tag-1", 0)
    assert [item["id"] for item in (await client.get("/api/spools")).json()] == [spool["id"]]
    assert (await client.get("/api/spools/by-tag/tag-1")).json()["id"] == spool["id"]


async def test_a_tag_nobody_has_is_a_404(client: AsyncClient):
    response = await client.get("/api/spools/by-tag/nothing")
    assert (response.status_code, response.json()["detail"]) == (404, "No spool has this tag")


async def test_two_spools_cannot_share_a_tag(client: AsyncClient):
    await client.post("/api/spools", json=SPOOL)
    response = await client.post("/api/spools", json=SPOOL)
    assert (response.status_code, response.json()["detail"]) == (409, "Another spool already has this tag")


async def test_updating_a_spool_changes_the_given_fields(client: AsyncClient):
    spool = (await client.post("/api/spools", json=SPOOL)).json()
    response = await client.patch(f"/api/spools/{spool['id']}", json={"notes": "dry", "current_weight_g": 800})
    body = response.json()
    assert (response.status_code, body["notes"], body["current_weight_g"], body["brand"]) == (
        200,
        "dry",
        800,
        "Prusament",
    )


async def test_an_update_without_fields_is_a_422(client: AsyncClient):
    spool = (await client.post("/api/spools", json=SPOOL)).json()
    response = await client.patch(f"/api/spools/{spool['id']}", json={})
    assert (response.status_code, response.json()["detail"]) == (422, "No fields to update")


async def test_an_empty_tag_clears_the_tag(client: AsyncClient):
    spool = (await client.post("/api/spools", json=SPOOL)).json()
    body = (await client.patch(f"/api/spools/{spool['id']}", json={"tag_id": ""})).json()
    assert body["tag_id"] is None


async def test_updating_an_unknown_spool_is_a_404(client: AsyncClient):
    response = await client.patch("/api/spools/99", json={"notes": "x"})
    assert (response.status_code, response.json()["detail"]) == (404, "Spool not found")


async def test_a_tag_of_another_spool_is_a_409_on_update(client: AsyncClient):
    await client.post("/api/spools", json=SPOOL)
    other = (await client.post("/api/spools", json={**SPOOL, "tag_id": "tag-2"})).json()
    response = await client.patch(f"/api/spools/{other['id']}", json={"tag_id": "tag-1"})
    assert response.status_code == 409


async def test_changing_the_price_recalculates_the_prints_of_the_spool(client: AsyncClient, provider_overrides):
    install_fakes(provider_overrides, moonraker=FakeMoonraker(), influx=FakeInflux())
    spool = (await client.post("/api/spools", json=SPOOL)).json()
    response = await client.patch(f"/api/spools/{spool['id']}", json={"cost_per_gram": 0.05})
    assert response.json()["cost_per_gram"] == 0.05


async def test_a_spool_without_prints_can_be_deleted(client: AsyncClient):
    spool = (await client.post("/api/spools", json=SPOOL)).json()
    assert (await client.delete(f"/api/spools/{spool['id']}")).status_code == 204
    assert (await client.get("/api/spools")).json() == []


async def test_a_spool_with_linked_prints_cannot_be_deleted(client: AsyncClient, database, spool_repository):
    spool = (await client.post("/api/spools", json=SPOOL)).json()
    await spool_repository.link_print_spool("job-1", spool["id"], 5.0)
    response = await client.delete(f"/api/spools/{spool['id']}")
    assert (response.status_code, response.json()["detail"]) == (409, "Spool has linked prints — unlink first")


async def test_changing_the_price_asks_the_recalculator_for_that_spool(client: AsyncClient, provider_overrides):
    asked: list[int] = []

    async def recalculate(spool_id: int) -> None:
        asked.append(spool_id)

    override_provider(provider_overrides, provide_spool_price_recalculator, recalculate)
    spool = (await client.post("/api/spools", json=SPOOL)).json()
    await client.patch(f"/api/spools/{spool['id']}", json={"cost_per_gram": 0.06})
    await client.patch(f"/api/spools/{spool['id']}", json={"notes": "no price change"})
    await asyncio.sleep(0)
    assert asked == [spool["id"]]


def test_the_default_price_recalculator_is_the_one_of_the_history_reconciler_of_the_app():
    history_reconciler = SimpleNamespace(recalculate_spool_prints=object())
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(history_reconciler=history_reconciler)))
    assert provide_spool_price_recalculator(request) is history_reconciler.recalculate_spool_prints
