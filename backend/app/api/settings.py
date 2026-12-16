from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.system_setting import SystemSetting
from app.notifiers.gmail_sender import GmailNotifier
from app.schemas.campaign import TestGmailRequest

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
async def get_settings(db: AsyncSession = Depends(get_db)) -> dict:
    result = await db.execute(select(SystemSetting))
    return {row.key: row.value for row in result.scalars().all()}


@router.put("")
async def upsert_settings(payload: dict, db: AsyncSession = Depends(get_db)) -> dict:
    for k, v in payload.items():
        row = await db.get(SystemSetting, k)
        if row:
            row.value = v
        else:
            db.add(SystemSetting(key=k, value=v))
    await db.commit()
    return payload


@router.post("/test-gmail")
async def test_gmail(payload: TestGmailRequest) -> dict:
    notifier = GmailNotifier()
    if not notifier.is_configured():
        raise HTTPException(status_code=400, detail="Gmail SMTP is not configured in .env")
    ok = await notifier.send_test_email(recipient=payload.recipient)
    return {"sent": ok}
