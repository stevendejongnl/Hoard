from typing import Any

from fastapi import APIRouter, HTTPException

from app.spools.domain.changes import NoSpoolChangesError
from app.spools.domain.errors import (
    DuplicateSpoolTagError,
    SpoolInUseError,
    SpoolNotFoundError,
    SpoolTagNotFoundError,
)
from app.spools.interface.dependencies import Spools
from app.spools.interface.schemas import SpoolCreate, SpoolUpdate

router = APIRouter(prefix="/api/spools", tags=["spools"])

DUPLICATE_TAG_TEXT = "Another spool already has this tag"


@router.get("")
async def list_spools(spools: Spools) -> list[dict[str, Any]]:
    return await spools.list_spools()


@router.get("/by-tag/{tag_id}")
async def find_spool_by_tag(tag_id: str, spools: Spools) -> dict[str, Any]:
    try:
        return await spools.find_spool_by_tag(tag_id)
    except SpoolTagNotFoundError as exc:
        raise HTTPException(404, "No spool has this tag") from exc


@router.post("", status_code=201)
async def create_spool(body: SpoolCreate, spools: Spools) -> dict[str, Any]:
    try:
        return await spools.create_spool(body.model_dump())
    except DuplicateSpoolTagError as exc:
        raise HTTPException(409, DUPLICATE_TAG_TEXT) from exc


@router.patch("/{spool_id}")
async def update_spool(spool_id: int, body: SpoolUpdate, spools: Spools) -> dict[str, Any]:
    try:
        return await spools.update_spool(spool_id, body.model_dump())
    except NoSpoolChangesError as exc:
        raise HTTPException(422, "No fields to update") from exc
    except DuplicateSpoolTagError as exc:
        raise HTTPException(409, DUPLICATE_TAG_TEXT) from exc
    except SpoolNotFoundError as exc:
        raise HTTPException(404, "Spool not found") from exc


@router.delete("/{spool_id}", status_code=204)
async def delete_spool(spool_id: int, spools: Spools) -> None:
    try:
        await spools.delete_spool(spool_id)
    except SpoolInUseError as exc:
        raise HTTPException(409, "Spool has linked prints — unlink first") from exc
