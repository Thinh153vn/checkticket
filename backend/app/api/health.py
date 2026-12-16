from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.source_health import SourceHealth
from app.schemas.campaign import SourceHealthOut

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("", response_model=list[SourceHealthOut])
async def list_source_health(db: AsyncSession = Depends(get_db)) -> list[SourceHealth]:
    result = await db.execute(select(SourceHealth).order_by(SourceHealth.source.asc()))
    return list(result.scalars().all())
