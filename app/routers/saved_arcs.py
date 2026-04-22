"""CRUD for user-saved arcs (the heart of the returning-user experience)."""
from __future__ import annotations

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.models.search import SavedArcCreate, SavedArcResponse
from app.models.track import SavedArc

router = APIRouter()


def _serialize(arc: SavedArc) -> SavedArcResponse:
    return SavedArcResponse(
        id=str(arc.id),
        user_id=arc.user_id,
        name=arc.name,
        arc_points=arc.arc_points,
        created_at=arc.created_at.isoformat() if arc.created_at else "",
    )


@router.post("", response_model=SavedArcResponse, status_code=201)
async def create_saved_arc(
    payload: SavedArcCreate,
    db: AsyncSession = Depends(get_db),
):
    if not payload.arc_points:
        raise HTTPException(status_code=400, detail="arc_points must be non-empty")
    arc = SavedArc(
        user_id=payload.user_id,
        name=payload.name,
        arc_points=payload.arc_points,
    )
    db.add(arc)
    await db.commit()
    await db.refresh(arc)
    return _serialize(arc)


@router.get("", response_model=List[SavedArcResponse])
async def list_saved_arcs(
    user_id: str = Query(..., description="User identifier"),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(SavedArc)
        .where(SavedArc.user_id == user_id)
        .order_by(SavedArc.created_at.desc())
        .limit(limit)
    )
    arcs = result.scalars().all()
    return [_serialize(a) for a in arcs]


@router.get("/{arc_id}", response_model=SavedArcResponse)
async def get_saved_arc(arc_id: str, db: AsyncSession = Depends(get_db)):
    try:
        as_uuid = uuid.UUID(arc_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid arc id") from exc

    result = await db.execute(select(SavedArc).where(SavedArc.id == as_uuid))
    arc = result.scalar_one_or_none()
    if arc is None:
        raise HTTPException(status_code=404, detail="Saved arc not found")
    return _serialize(arc)


@router.delete("/{arc_id}", status_code=204)
async def delete_saved_arc(arc_id: str, db: AsyncSession = Depends(get_db)):
    try:
        as_uuid = uuid.UUID(arc_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid arc id") from exc

    result = await db.execute(
        delete(SavedArc).where(SavedArc.id == as_uuid).returning(SavedArc.id)
    )
    if result.scalar_one_or_none() is None:
        await db.rollback()
        raise HTTPException(status_code=404, detail="Saved arc not found")
    await db.commit()
