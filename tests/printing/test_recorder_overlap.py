from app.printing.composition import RecordingServices
from tests.printing.test_recorder import World, build_recorder, completed_job


class OverlappingWorld(World):
    """While the live path waits for the sensors, the reconcile finds the same print."""

    def __init__(self) -> None:
        super().__init__()
        self.reconcile_target: RecordingServices | None = None

    async def sleep(self, seconds: float) -> None:
        await super().sleep(seconds)
        if self.reconcile_target is not None:
            await self.reconcile_target.cost_recording.record_print(completed_job(), skip_settle=True)


async def test_a_print_that_is_being_recorded_is_not_recorded_again_by_the_reconcile() -> None:
    world = OverlappingWorld()
    target = build_recorder(world)
    world.reconcile_target = target
    await target.cost_recording.record_print(completed_job())
    assert len(world.journal.named("influx.write_print_job")) == 1


async def test_a_print_can_be_recorded_again_after_the_first_record_failed() -> None:
    world = World()
    target = build_recorder(world)
    world.influx.fail = True
    await target.cost_recording.record_print(completed_job(), skip_settle=True)
    world.influx.fail = False
    await target.cost_recording.record_print(completed_job(), skip_settle=True)
    assert len(world.journal.named("influx.write_print_job")) == 1
