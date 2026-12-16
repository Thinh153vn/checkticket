from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.campaign import Campaign
from app.models.price_record import PriceRecord
from app.schemas.campaign import PriceRecordOut

router = APIRouter(prefix="/api/prices", tags=["prices"])


@router.get("/{campaign_id}", response_model=list[PriceRecordOut])
async def get_campaign_prices(
    campaign_id: int, limit: int = 200, db: AsyncSession = Depends(get_db)
) -> list[PriceRecord]:
    campaign = await db.get(Campaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    result = await db.execute(
        select(PriceRecord)
        .where(PriceRecord.campaign_id == campaign_id)
        .order_by(PriceRecord.fetched_at.desc(), PriceRecord.normalized_price.asc())
        .limit(limit)
    )
    return list(result.scalars().all())
