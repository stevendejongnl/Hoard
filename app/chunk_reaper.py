"""Removes the folders of uploads that were started and never finished."""

import asyncio
import logging
import shutil
from collections.abc import Awaitable, Callable
from pathlib import Path

log = logging.getLogger(__name__)

ABANDONED_AFTER_SECONDS = 24 * 60 * 60
REAP_EVERY_SECONDS = 60 * 60


def newest_change(folder: Path) -> float:
    """The latest modification time of a folder or of anything in it."""
    return max(path.stat().st_mtime for path in [folder, *folder.iterdir()])


def is_abandoned(folder: Path, now: float) -> bool:
    try:
        return now - newest_change(folder) > ABANDONED_AFTER_SECONDS
    except FileNotFoundError:
        return False  # the upload finished while the folder was read


def remove_abandoned_uploads(directory: Path, clock: Callable[[], float]) -> list[str]:
    """Remove the upload folders that nothing was added to for a day; return their names."""
    if not directory.is_dir():
        return []
    now = clock()
    abandoned = [folder for folder in directory.iterdir() if folder.is_dir() and is_abandoned(folder, now)]
    for folder in abandoned:
        shutil.rmtree(folder, ignore_errors=True)
    return [folder.name for folder in abandoned]


def reap_and_log(directory: Path, clock: Callable[[], float]) -> None:
    try:
        removed = remove_abandoned_uploads(directory, clock)
    except Exception:
        log.exception("could not remove abandoned uploads from %s", directory)
        return
    if removed:
        log.info("removed %d abandoned upload folders", len(removed))


async def run_chunk_reaper(
    directory: Path,
    clock: Callable[[], float],
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Clean at once, which is the start of the app, and again every hour."""
    while True:
        reap_and_log(directory, clock)
        await sleep(REAP_EVERY_SECONDS)
