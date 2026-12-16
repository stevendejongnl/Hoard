from typing import Any

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.printing.interface.print_dependencies import Assignment, History, Restore
from app.printing.interface.print_error_mapping import answer_print_errors

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("")
async def list_history(
    history_page: History,
    limit: int = Query(20, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    with answer_print_errors():
        return await history_page.list_page(limit, offset)


class SpoolAssign(BaseModel):
    spool_id: int


@router.patch("/{job_id}/spool")
async def assign_spool(job_id: str, body: SpoolAssign, assignment: Assignment) -> dict[str, Any]:
    with answer_print_errors():
        costs_booked = await assignment.assign(job_id, body.spool_id)
    if not costs_booked:
        return {"job_id": job_id, "spool_id": body.spool_id, "costs_pending": True}
    return {"job_id": job_id, "spool_id": body.spool_id}


@router.post("/{job_id}/recalculate")
async def recalculate_cost(job_id: str, assignment: Assignment) -> dict[str, Any]:
    """Recalculate cost for a print job using its existing spool assignment."""
    with answer_print_errors():
        spool_id = await assignment.recalculate(job_id)
    return {"job_id": job_id, "spool_id": spool_id}


@router.post("/{job_id}/restore")
async def restore_costs(job_id: str, cost_restore: Restore) -> dict[str, Any]:
    """Recalculate and restore InfluxDB cost data for a print from HA history.

    Works without a spool — electricity only. Filament cost stays 0 unless a spool is assigned.
    Safe to run for any completed print, even if InfluxDB entry was lost or corrupted.
    """
    with answer_print_errors():
        costs = await cost_restore.restore(job_id)
    return {"job_id": job_id, **costs}
