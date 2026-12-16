import asyncio
import random
from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.source_health import SourceHealth


async def stagger_delay(min_sec: float = 3.0, max_sec: float = 10.0) -> None:
    await asyncio.sleep(random.uniform(min_sec, max_sec))


async def get_or_create_health(db: AsyncSession, source: str) -> SourceHealth:
    health = await db.get(SourceHealth, source)
    if not health:
        health = SourceHealth(source=source, status="HEALTHY", consecutive_failures=0)
        db.add(health)
        await db.flush()
    return health


async def can_use_source(db: AsyncSession, source: str, now: datetime | None = None) -> bool:
    current = now or datetime.now(timezone.utc)
    health = await get_or_create_health(db, source)

    if health.status == "BLOCKED" and health.paused_until is not None:
        paused_dt = (
            health.paused_until
            if health.paused_until.tzinfo
            else health.paused_until.replace(tzinfo=timezone.utc)
        )
        if current < paused_dt:
            return False
        health.status = "DEGRADED"
        health.consecutive_failures = 0
        health.paused_until = None
        await db.flush()

    return True


async def record_source_success(
    db: AsyncSession, source: str, now: datetime | None = None
) -> SourceHealth:
    current = now or datetime.now(timezone.utc)
    health = await get_or_create_health(db, source)
    health.status = "HEALTHY"
    health.consecutive_failures = 0
    health.paused_until = None
    health.last_success_at = current
    await db.flush()
    return health


async def record_source_failure(
    db: AsyncSession,
    source: str,
    pause_hours: float = 2.0,
    now: datetime | None = None,
) -> tuple[SourceHealth, bool]:
    current = now or datetime.now(timezone.utc)
    health = await get_or_create_health(db, source)
    health.consecutive_failures += 1

    tripped_now = False
    if health.consecutive_failures >= 3 and health.status != "BLOCKED":
        health.status = "BLOCKED"
        health.paused_until = current + timedelta(hours=pause_hours)
        tripped_now = True
    elif health.status == "HEALTHY":
        health.status = "DEGRADED"

    await db.flush()
    return health, tripped_now
