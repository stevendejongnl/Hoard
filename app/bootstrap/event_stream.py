"""The server-sent events that the dashboard listens to."""

import asyncio
from typing import Any

from fastapi import Request
from fastapi.responses import StreamingResponse

from app.routes.dependencies import EventHub


async def event_stream(request: Request, event_hub: Any, ping_seconds: float = 15.0):
    queue = event_hub.subscribe()
    try:
        while not await request.is_disconnected():
            try:
                yield await asyncio.wait_for(queue.get(), timeout=ping_seconds)
            except TimeoutError:
                yield ": ping\n\n"
    finally:
        event_hub.unsubscribe(queue)


async def stream(request: Request, event_hub: EventHub):
    return StreamingResponse(
        event_stream(request, event_hub),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
