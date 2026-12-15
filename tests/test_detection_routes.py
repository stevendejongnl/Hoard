from pathlib import Path
from typing import Any

import pytest
from httpx import AsyncClient

from app.db import Database
from app.routes.dependencies import provide_event_hub
from tests.route_fakes import ProviderOverrides, install_settings, override_provider


class FakeHub:
    def __init__(self, last: dict[str, Any] | None = None) -> None:
        self.last = last or {}

    def last_value(self, kind: str) -> dict[str, Any]:
        return self.last if kind == "detection" else {}


@pytest.fixture
def hub(provider_overrides: ProviderOverrides) -> FakeHub:
    fake = FakeHub()
    override_provider(provider_overrides, provide_event_hub, fake)
    return fake


async def add_alert(
    database: Database, score: float = 0.8, verdict: str | None = None, uploads_directory: Path | None = None
) -> int:
    alert_id = await database.add_detection_alert(1000, "benchy.gcode", score, [])
    if verdict:
        await database.set_detection_verdicts([alert_id], verdict)
    if uploads_directory is not None:
        frames = uploads_directory / "detections"
        frames.mkdir(parents=True, exist_ok=True)
        (frames / f"{alert_id}.jpg").write_bytes(b"jpeg-bytes")
        await database.mark_detection_alert_has_frame(alert_id)
    return alert_id


async def test_without_a_detector_the_status_is_off(client: AsyncClient, hub: FakeHub, provider_overrides):
    install_settings(provider_overrides, detector_url="")
    body = (await client.get("/api/detection")).json()
    assert (body["configured"], body["state"]) == (False, "off")


async def test_with_a_detector_the_status_is_what_the_watcher_announced(
    client: AsyncClient, hub: FakeHub, provider_overrides
):
    install_settings(provider_overrides, detector_url="http://detector:3333")
    hub.last = {"state": "watching", "score": 0.2}
    body = (await client.get("/api/detection")).json()
    assert (body["configured"], body["state"], body["score"]) == (True, "watching", 0.2)


async def test_a_detector_in_the_network_does_not_send_frames_away(
    client: AsyncClient, hub: FakeHub, provider_overrides
):
    install_settings(provider_overrides, detector_backend="obico")
    assert (await client.get("/api/detection")).json()["frames_leave_network"] is False


@pytest.mark.parametrize("backend", ["vision", "chained"])
async def test_a_vision_model_sends_frames_away_and_the_status_says_so(
    client: AsyncClient, hub: FakeHub, provider_overrides, backend: str
):
    install_settings(provider_overrides, detector_backend=backend)
    assert (await client.get("/api/detection")).json()["frames_leave_network"] is True


async def test_the_vision_backend_is_configured_by_its_key_and_not_by_a_detector_address(
    client: AsyncClient, hub: FakeHub, provider_overrides
):
    install_settings(provider_overrides, detector_backend="vision", detector_url="", vision_api_key="key")
    assert (await client.get("/api/detection")).json()["configured"] is True


async def test_the_status_never_shows_the_detector_address(client: AsyncClient, hub: FakeHub, provider_overrides):
    install_settings(provider_overrides, detector_url="http://detector:3333")
    assert "detector:3333" not in (await client.get("/api/detection")).text


async def test_the_settings_start_as_the_defaults(client: AsyncClient, hub: FakeHub):
    body = (await client.get("/api/detection/settings")).json()
    assert (body["threshold"], body["action"], body["enabled"]) == (0.5, "notify", True)


async def test_changed_settings_are_kept_and_the_others_stay(client: AsyncClient, hub: FakeHub):
    response = await client.put("/api/detection/settings", json={"threshold": 0.7, "action": "pause"})
    assert response.status_code == 200
    body = (await client.get("/api/detection/settings")).json()
    assert (body["threshold"], body["action"], body["interval_seconds"]) == (0.7, "pause", 10)


async def test_settings_that_make_no_sense_are_refused_and_not_kept(client: AsyncClient, hub: FakeHub):
    response = await client.put("/api/detection/settings", json={"threshold": 3})
    assert response.status_code == 422
    assert (await client.get("/api/detection/settings")).json()["threshold"] == 0.5


async def test_alerts_list_with_the_address_of_their_frame(
    client: AsyncClient, database, hub: FakeHub, uploads_directory: Path
):
    with_frame = await add_alert(database, uploads_directory=uploads_directory)
    without_frame = await add_alert(database)
    alerts = {alert["id"]: alert for alert in (await client.get("/api/detection/alerts")).json()}
    assert alerts[with_frame]["frame_url"] == f"/api/detection/alerts/{with_frame}/frame"
    assert alerts[without_frame]["frame_url"] is None


async def test_alerts_can_be_listed_by_verdict(client: AsyncClient, database, hub: FakeHub):
    await add_alert(database, verdict="real")
    unlabelled = await add_alert(database)
    alerts = (await client.get("/api/detection/alerts", params={"verdict": "unlabelled"})).json()
    assert [alert["id"] for alert in alerts] == [unlabelled]


async def test_the_frame_of_an_alert_is_served_as_an_image(
    client: AsyncClient, database, hub: FakeHub, uploads_directory: Path
):
    alert_id = await add_alert(database, uploads_directory=uploads_directory)
    response = await client.get(f"/api/detection/alerts/{alert_id}/frame")
    assert (response.status_code, response.content, response.headers["content-type"]) == (
        200,
        b"jpeg-bytes",
        "image/jpeg",
    )


async def test_an_alert_without_a_frame_has_no_frame_to_serve(client: AsyncClient, database, hub: FakeHub):
    alert_id = await add_alert(database)
    assert (await client.get(f"/api/detection/alerts/{alert_id}/frame")).status_code == 404


async def test_several_alerts_get_a_verdict_at_once(client: AsyncClient, database, hub: FakeHub):
    first, second = await add_alert(database), await add_alert(database)
    response = await client.post("/api/detection/alerts/verdicts", json={"ids": [first, second], "verdict": "real"})
    assert response.status_code == 200
    verdicts = {alert["id"]: alert["verdict"] for alert in (await client.get("/api/detection/alerts")).json()}
    assert verdicts == {first: "real", second: "real"}


@pytest.mark.parametrize("body", [{"ids": [1], "verdict": "maybe"}, {"ids": [], "verdict": "real"}])
async def test_a_verdict_that_makes_no_sense_is_refused(client: AsyncClient, hub: FakeHub, body):
    assert (await client.post("/api/detection/alerts/verdicts", json=body)).status_code == 422


async def test_the_status_suggests_a_threshold_from_the_verdicts(client: AsyncClient, database, hub: FakeHub):
    for score in (0.55, 0.6, 0.62):
        await add_alert(database, score=score, verdict="false_alarm")
    suggestion = (await client.get("/api/detection")).json()["suggestion"]
    assert suggestion["threshold"] == 0.64


async def test_more_verdict_ids_than_alerts_are_kept_is_refused_not_a_server_error(client: AsyncClient, hub: FakeHub):
    response = await client.post(
        "/api/detection/alerts/verdicts", json={"ids": list(range(1, 40001)), "verdict": "real"}
    )
    assert response.status_code == 422
