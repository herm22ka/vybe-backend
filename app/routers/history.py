"""Read-only search history for returning users."""
from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.models.search import SearchHistoryResponse
from app.models.track import SearchHistory

router = APIRouter()


def _serialize(entry: SearchHistory) -> SearchHistoryResponse:
    return SearchHistoryResponse(
        id=str(entry.id),
        user_id=entry.user_id,
        query_type=entry.query_type,
        query_text=entry.query_text,
        arc_points=entry.arc_points,
        result_ids=entry.result_ids,
        created_at=entry.created_at.isoformat() if entry.created_at else "",
    )


@router.get("", response_model=List[SearchHistoryResponse])
async def list_history(
    user_id: str = Query(..., description="User identifier"),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(SearchHistory)
        .where(SearchHistory.user_id == user_id)
        .order_by(SearchHistory.created_at.desc())
        .limit(limit)
    )
    entries = result.scalars().all()
    return [_serialize(e) for e in entries]
