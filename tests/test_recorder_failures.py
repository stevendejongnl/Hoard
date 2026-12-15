"""A failing history handler is logged, and a failing charge does not keep the cost of a print from being recorded."""

import logging

import pytest

from app import recorder
from tests.test_recorder import FakeDatabase, World, build_recorder, completed_job


class DatabaseThatFailsToCharge(FakeDatabase):
    async def note_print_start(self, job_id, spool_id):
        self.journal.record("db.note_print_start", job_id, spool_id)

    async def charge_print(self, job_id, grams):
        raise RuntimeError("database locked")


class TargetThatFailsToFinish:
    async def note_print_start(self, job):
        return None

    async def finish_print(self, job):
        raise RuntimeError("finish exploded")


async def test_a_failed_charge_does_not_keep_a_completed_print_from_being_recorded() -> None:
    world = World()
    world.database = DatabaseThatFailsToCharge(world.journal)
    await build_recorder(world).finish_print(completed_job())
    assert len(world.journal.named("influx.write_print_job")) == 1


async def test_a_failing_history_handler_is_logged_and_does_not_break_the_drain(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.ERROR, logger="app.recorder"):
        await recorder.handle_history_changed(
            [{"action": "finished", "job": {"job_id": "a"}}], target=TargetThatFailsToFinish()
        )
        await recorder.drain_history_tasks()
    assert "finish exploded" in caplog.text


class DatabaseThatCharges(FakeDatabase):
    async def note_print_start(self, job_id, spool_id):
        self.journal.record("db.note_print_start", job_id, spool_id)

    async def charge_print(self, job_id, grams):
        self.journal.record("db.charge_print", job_id, grams)
        return False


async def test_a_completed_print_asks_for_the_metadata_of_its_file_once() -> None:
    world = World()
    world.database = DatabaseThatCharges(world.journal)
    await build_recorder(world).finish_print(completed_job())
    assert world.moonraker.metadata_requests == 1


async def test_a_print_that_was_cancelled_asks_for_no_metadata() -> None:
    world = World()
    world.database = DatabaseThatCharges(world.journal)
    await build_recorder(world).finish_print(completed_job(status="cancelled"))
    assert world.moonraker.metadata_requests == 0
