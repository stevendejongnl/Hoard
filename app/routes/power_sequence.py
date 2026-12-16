from collections.abc import Callable

from fastapi import APIRouter, HTTPException

from app.power.domain.power_sequence import PrintRunningError, SequenceBusyError
from app.routes.dependencies import PowerSequenceControl

router = APIRouter(prefix="/api/control/power-sequence", tags=["control"])


def _begin(command: Callable[[], None]) -> None:
    try:
        command()
    except SequenceBusyError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("")
async def get_power_sequence(sequence: PowerSequenceControl) -> dict:
    """The power of the printer step by step: what is on, what is ready and what is happening."""
    return await sequence.describe()


@router.post("/start")
async def start_printer_power(sequence: PowerSequenceControl) -> dict:
    """Switch on everything the printer needs, one step after the other, until Klipper is ready."""
    _begin(sequence.start)
    return await sequence.describe()


@router.post("/shut-down")
async def shut_down_printer(sequence: PowerSequenceControl) -> dict:
    """Switch the printer off, shut its computer down and then cut the power of both and of what hangs on them."""
    try:
        await sequence.check_may_shut_down()
    except PrintRunningError as exc:
        raise HTTPException(409, str(exc)) from exc
    _begin(sequence.shut_down)
    return await sequence.describe()


@router.post("/stop")
async def stop_power_sequence(sequence: PowerSequenceControl) -> dict:
    """Stop starting or shutting down, and leave the power as it is now."""
    await sequence.stop()
    return await sequence.describe()
