from types import SimpleNamespace

import pytest
from httpx import AsyncClient

from app.push_client import PushNotifier
from app.routes.dependencies import provide_push_notifier
from tests.route_fakes import override_provider

SUBSCRIPTION = {"endpoint": "https://push.example/1", "keys": {"p256dh": "key", "auth": "secret"}}


@pytest.mark.parametrize("keys", [{}, {"p256dh": "key"}, {"auth": "secret"}])
async def test_a_subscription_with_missing_keys_is_a_422_and_is_not_stored(client: AsyncClient, database, keys):
    subscription = {"endpoint": "https://push.example/1", "keys": keys}
    response = await client.post("/api/push/subscribe", json=subscription)
    assert response.status_code == 422
    assert await database.get_push_subscriptions() == []


@pytest.mark.parametrize("endpoint", ["http://push.example/1", "x", "file:///etc/passwd", "ftp://push.example/1"])
async def test_a_subscription_endpoint_that_is_not_https_is_a_422(client: AsyncClient, database, endpoint):
    subscription = {"endpoint": endpoint, "keys": {"p256dh": "key", "auth": "secret"}}
    response = await client.post("/api/push/subscribe", json=subscription)
    assert response.status_code == 422
    assert await database.get_push_subscriptions() == []


async def test_the_push_subscription_can_be_added_and_removed(client: AsyncClient, database):
    assert (await client.post("/api/push/subscribe", json=SUBSCRIPTION)).json() == {"status": "ok"}
    assert [row["endpoint"] for row in await database.get_push_subscriptions()] == ["https://push.example/1"]
    response = await client.post("/api/push/unsubscribe", json={"endpoint": "https://push.example/1"})
    assert response.json() == {"status": "ok"}
    assert await database.get_push_subscriptions() == []


async def test_subscribing_again_with_new_keys_replaces_the_keys(client: AsyncClient, database):
    await client.post("/api/push/subscribe", json=SUBSCRIPTION)
    renewed = {**SUBSCRIPTION, "keys": {"p256dh": "new-key", "auth": "new-secret"}}
    await client.post("/api/push/subscribe", json=renewed)
    rows = await database.get_push_subscriptions()
    assert [(row["endpoint"], row["p256dh"], row["auth"]) for row in rows] == [
        ("https://push.example/1", "new-key", "new-secret")
    ]


async def test_unsubscribing_an_endpoint_that_is_not_stored_leaves_the_others(client: AsyncClient, database):
    await client.post("/api/push/subscribe", json=SUBSCRIPTION)
    response = await client.post("/api/push/unsubscribe", json={"endpoint": "https://push.example/other"})
    assert response.status_code == 200
    assert [row["endpoint"] for row in await database.get_push_subscriptions()] == ["https://push.example/1"]


async def test_unsubscribing_without_an_endpoint_is_a_422(client: AsyncClient):
    assert (await client.post("/api/push/unsubscribe", json={})).status_code == 422


async def test_the_vapid_public_key_is_the_key_of_the_notifier(client: AsyncClient, database, provider_overrides):
    notifier = PushNotifier(database, app_settings=SimpleNamespace(vapid_public_key="public-key-1"))
    override_provider(provider_overrides, provide_push_notifier, notifier)
    response = await client.get("/api/push/vapid-public-key")
    assert (response.status_code, response.json()) == (200, {"key": "public-key-1"})
