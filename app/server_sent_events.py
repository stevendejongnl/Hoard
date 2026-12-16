import asyncio
import json
from typing import Any


class SSEHub:
    def __init__(self, queue_size: int = 100) -> None:
        self._queue_size = queue_size
        self._queues: list[asyncio.Queue[str]] = []
        self._cache: dict[str, dict[str, Any]] = {}  # last known value per event type

    def subscribe(self) -> asyncio.Queue[str]:
        q: asyncio.Queue[str] = asyncio.Queue(maxsize=self._queue_size)
        self._queues.append(q)
        # replay cached values immediately so new clients don't wait up to 30s
        for event, data in self._cache.items():
            q.put_nowait(f"event: {event}\ndata: {json.dumps(data)}\n\n")
        return q

    def unsubscribe(self, q: asyncio.Queue[str]) -> None:
        try:
            self._queues.remove(q)
        except ValueError:
            pass

    async def broadcast(self, event: str, data: dict[str, Any]) -> None:
        self._cache[event] = data
        if not self._queues:
            return
        msg = f"event: {event}\ndata: {json.dumps(data)}\n\n"
        for q in list(self._queues):
            self._put_newest(q, msg)

    def _put_newest(self, q: asyncio.Queue[str], msg: str) -> None:
        """A client that does not keep up loses its oldest message, so its queue stays small."""
        if q.full():
            q.get_nowait()
        q.put_nowait(msg)

    def last_value(self, event: str) -> dict[str, Any]:
        """The last data broadcast for an event, or an empty dictionary when there was none."""
        return self._cache.get(event, {})

    @property
    def client_count(self) -> int:
        return len(self._queues)
