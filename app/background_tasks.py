import asyncio
import logging
from collections.abc import Coroutine
from typing import Any

logger = logging.getLogger(__name__)

_running_tasks: set[asyncio.Task] = set()


async def _run_logged(name: str, work: Coroutine[Any, Any, Any]) -> None:
    try:
        await work
    except Exception:
        logger.exception("background task %s failed", name)


def run_in_background(
    name: str, work: Coroutine[Any, Any, Any], running_tasks: set[asyncio.Task] | None = None
) -> asyncio.Task:
    """Start the work and keep a reference to it until it is done; a failure is logged."""
    kept = _running_tasks if running_tasks is None else running_tasks
    task = asyncio.create_task(_run_logged(name, work))
    kept.add(task)
    task.add_done_callback(kept.discard)
    return task
