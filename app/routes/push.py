from fastapi import APIRouter
from pydantic import BaseModel, field_validator

from app.routes.dependencies import Database, PushNotifierControl

router = APIRouter(prefix="/api/push", tags=["push"])


class PushSubscriptionKeys(BaseModel):
    p256dh: str
    auth: str


class PushSubscriptionIn(BaseModel):
    endpoint: str
    keys: PushSubscriptionKeys

    @field_validator("endpoint")
    @classmethod
    def require_https_endpoint(cls, endpoint: str) -> str:
        if not endpoint.startswith("https://"):
            raise ValueError("The endpoint must be an https URL")
        return endpoint


class PushUnsubscribeIn(BaseModel):
    endpoint: str


@router.get("/vapid-public-key")
async def vapid_public_key(notifier: PushNotifierControl) -> dict[str, str]:
    return {"key": notifier.vapid_public_key()}


@router.post("/subscribe")
async def subscribe(sub: PushSubscriptionIn, database: Database) -> dict[str, str]:
    await database.add_push_subscription(sub.endpoint, sub.keys.p256dh, sub.keys.auth)
    return {"status": "ok"}


@router.post("/unsubscribe")
async def unsubscribe(sub: PushUnsubscribeIn, database: Database) -> dict[str, str]:
    await database.remove_push_subscription(sub.endpoint)
    return {"status": "ok"}
