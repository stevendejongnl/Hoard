import pytest
from httpx import AsyncClient

from app import db


@pytest.mark.parametrize("keys", [{}, {"p256dh": "key"}, {"auth": "secret"}])
async def test_a_subscription_with_missing_keys_is_a_422_and_is_not_stored(client: AsyncClient, keys):
    subscription = {"endpoint": "https://push.example/1", "keys": keys}
    response = await client.post("/api/push/subscribe", json=subscription)
    assert response.status_code == 422
    assert await db.get_push_subscriptions() == []


@pytest.mark.parametrize("endpoint", ["http://push.example/1", "x", "file:///etc/passwd", "ftp://push.example/1"])
async def test_a_subscription_endpoint_that_is_not_https_is_a_422(client: AsyncClient, endpoint):
    subscription = {"endpoint": endpoint, "keys": {"p256dh": "key", "auth": "secret"}}
    response = await client.post("/api/push/subscribe", json=subscription)
    assert response.status_code == 422
    assert await db.get_push_subscriptions() == []
