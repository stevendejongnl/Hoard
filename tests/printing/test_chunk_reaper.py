import asyncio
import os
from pathlib import Path

import pytest

from app.printing.infrastructure.chunk_reaper import ABANDONED_AFTER_SECONDS, remove_abandoned_uploads, run_chunk_reaper

NOW = 2_000_000_000.0


def make_upload(directory: Path, name: str, age_seconds: float) -> Path:
    folder = directory / name
    folder.mkdir(parents=True)
    chunk = folder / "chunk_0000"
    chunk.write_bytes(b"part")
    stamp = NOW - age_seconds
    os.utime(chunk, (stamp, stamp))
    os.utime(folder, (stamp, stamp))
    return folder


def test_an_upload_untouched_for_more_than_a_day_is_removed(tmp_path: Path) -> None:
    old = make_upload(tmp_path, "old-upload-1", ABANDONED_AFTER_SECONDS + 60)
    assert remove_abandoned_uploads(tmp_path, lambda: NOW) == ["old-upload-1"]
    assert not old.exists()


def test_an_upload_from_the_last_day_is_kept(tmp_path: Path) -> None:
    recent = make_upload(tmp_path, "recent-upload", ABANDONED_AFTER_SECONDS - 60)
    assert remove_abandoned_uploads(tmp_path, lambda: NOW) == []
    assert recent.exists()


def test_a_folder_with_a_chunk_that_arrived_lately_is_kept(tmp_path: Path) -> None:
    folder = make_upload(tmp_path, "busy-upload-1", ABANDONED_AFTER_SECONDS + 60)
    (folder / "chunk_0001").write_bytes(b"new")
    os.utime(folder / "chunk_0001", (NOW - 5, NOW - 5))
    assert remove_abandoned_uploads(tmp_path, lambda: NOW) == []
    assert folder.exists()


def test_a_missing_directory_is_nothing_to_do(tmp_path: Path) -> None:
    assert remove_abandoned_uploads(tmp_path / "absent", lambda: NOW) == []


def test_a_file_that_is_not_an_upload_folder_is_left_alone(tmp_path: Path) -> None:
    stray = tmp_path / "stray.txt"
    stray.write_text("x")
    os.utime(stray, (NOW - ABANDONED_AFTER_SECONDS * 2, NOW - ABANDONED_AFTER_SECONDS * 2))
    assert remove_abandoned_uploads(tmp_path, lambda: NOW) == []
    assert stray.exists()


class StopAfter:
    """A sleep that records the waits and ends the loop after a number of them."""

    def __init__(self, waits: int) -> None:
        self.waits = waits
        self.seconds: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.seconds.append(seconds)
        if len(self.seconds) >= self.waits:
            raise asyncio.CancelledError


async def test_the_reaper_cleans_at_once_and_then_every_hour(tmp_path: Path) -> None:
    old = make_upload(tmp_path, "old-upload-1", ABANDONED_AFTER_SECONDS + 60)
    sleep = StopAfter(waits=2)
    with pytest.raises(asyncio.CancelledError):
        await run_chunk_reaper(tmp_path, lambda: NOW, sleep)
    assert not old.exists()
    assert sleep.seconds == [3600, 3600]


async def test_the_reaper_cleans_again_after_each_wait(tmp_path: Path) -> None:
    clock = [NOW]
    make_upload(tmp_path, "late-upload-1", 3600)

    async def advance_a_day(seconds: float) -> None:
        clock[0] += ABANDONED_AFTER_SECONDS
        if clock[0] > NOW + ABANDONED_AFTER_SECONDS:
            raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await run_chunk_reaper(tmp_path, lambda: clock[0], advance_a_day)
    assert not (tmp_path / "late-upload-1").exists()


async def test_a_failing_clean_is_logged_and_the_reaper_goes_on(tmp_path: Path) -> None:
    sleep = StopAfter(waits=2)
    calls: list[int] = []

    def failing_clock() -> float:
        calls.append(1)
        raise OSError("disk gone")

    make_upload(tmp_path, "any-upload-01", 10)
    with pytest.raises(asyncio.CancelledError):
        await run_chunk_reaper(tmp_path, failing_clock, sleep)
    assert len(calls) == 2
