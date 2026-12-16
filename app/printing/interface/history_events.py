"""The history events of the printer: the start and the end of a print."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

log = logging.getLogger(__name__)


class PrintNotices(Protocol):
    async def note_print_start(self, job: dict[str, Any]) -> None: ...

    async def finish_print(self, job: dict[str, Any]) -> None: ...


history_tasks: set[asyncio.Task] = set()


async def run_logged(handle: Callable[[dict[str, Any]], Awaitable[None]], job: dict[str, Any]) -> None:
    try:
        await handle(job)
    except Exception:
        log.exception("recorder: handling a history event failed for %s", job.get("job_id"))


async def handle_history_changed(params: list[Any], target: PrintNotices) -> None:
    """Called by Moonraker WS on notify_history_changed: "added" is the start of a print, "finished" its end."""
    if not params:
        return
    event = params[0] if isinstance(params[0], dict) else {}
    action = event.get("action")
    if action not in ("added", "finished"):
        return
    handle = target.note_print_start if action == "added" else target.finish_print
    task = asyncio.create_task(run_logged(handle, event.get("job", {})))
    history_tasks.add(task)
    task.add_done_callback(history_tasks.discard)


async def drain_history_tasks() -> None:
    """Wait for the handlers of the history events that are still running."""
    await asyncio.gather(*history_tasks)
