from httpx import AsyncClient

from app.control.contracts import GRANT_SECONDS, REQUEST_SECONDS, ControlAccess
from app.routes.dependencies import provide_control_access
from tests.control.control_fakes import PassingTime
from tests.route_fakes import override_provider


async def install(provider_overrides) -> ControlAccess:
    access = ControlAccess()
    override_provider(provider_overrides, provide_control_access, access)
    return access


async def test_the_dashboard_sees_what_is_waiting_and_what_is_allowed(client: AsyncClient, provider_overrides):
    access = await install(provider_overrides)
    waiting = await access.request("claude", "level the bed")
    granted = await access.request("other", "")
    await access.allow(granted["id"])
    body = (await client.get("/api/control/access")).json()
    assert [(item["id"], item["client"]) for item in body["pending"]] == [(waiting["id"], "claude")]
    assert [item["client"] for item in body["granted"]] == ["other"]


async def test_the_person_allows_a_request(client: AsyncClient, provider_overrides):
    access = await install(provider_overrides)
    request = await access.request("claude", "")
    response = await client.post(f"/api/control/access/{request['id']}/allow")
    assert (response.status_code, response.json()) == (200, {"ok": True})
    assert access.is_granted("claude") is True


async def test_the_person_denies_a_request(client: AsyncClient, provider_overrides):
    access = await install(provider_overrides)
    request = await access.request("claude", "")
    assert (await client.post(f"/api/control/access/{request['id']}/deny")).status_code == 200
    assert access.is_granted("claude") is False
    assert access.snapshot()["pending"] == []


async def test_a_request_that_is_gone_is_a_404(client: AsyncClient, provider_overrides):
    await install(provider_overrides)
    assert (await client.post("/api/control/access/nope/allow")).status_code == 404
    assert (await client.post("/api/control/access/nope/deny")).status_code == 404


async def test_the_person_takes_the_access_back(client: AsyncClient, provider_overrides):
    access = await install(provider_overrides)
    request = await access.request("claude", "")
    await access.allow(request["id"])
    assert (await client.delete("/api/control/access/grants/claude")).status_code == 200
    assert access.is_granted("claude") is False
    assert (await client.delete("/api/control/access/grants/claude")).status_code == 404


async def test_a_request_that_expired_before_the_person_clicked_is_a_404(client: AsyncClient, provider_overrides):
    time = PassingTime()
    access = time.access()
    override_provider(provider_overrides, provide_control_access, access)
    request = await access.request("claude", "")
    time.now += REQUEST_SECONDS + 1
    assert (await client.post(f"/api/control/access/{request['id']}/allow")).status_code == 404
    assert access.is_granted("claude") is False
    assert (await client.get("/api/control/access")).json() == {"pending": [], "granted": []}


async def test_a_grant_that_ran_out_is_no_longer_shown_or_revocable(client: AsyncClient, provider_overrides):
    time = PassingTime()
    access = time.access()
    override_provider(provider_overrides, provide_control_access, access)
    request = await access.request("claude", "")
    await access.allow(request["id"])
    time.now += GRANT_SECONDS + 1
    assert (await client.get("/api/control/access")).json()["granted"] == []
    assert (await client.delete("/api/control/access/grants/claude")).status_code == 404
