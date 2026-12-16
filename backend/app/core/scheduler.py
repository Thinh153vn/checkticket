from app.collectors.skyscanner import SkyscannerCollector
import asyncio
import logging
from datetime import datetime, time, timedelta, timezone
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.collectors.mock_collector import MockCollector
from app.config import settings
from app.core.date_expander import expand_dates
from app.core.evaluator import FlightCandidate, evaluate_candidate
from app.core.normalizer import DEFAULT_BAGGAGE_FEES_JPY, normalize_price
from app.core.session_manager import (
    can_use_source,
    record_source_failure,
    record_source_success,
    stagger_delay,
)
from app.database import AsyncSessionLocal
from app.models.alert_log import AlertLog
from app.models.campaign import Campaign
from app.models.price_record import PriceRecord
from app.models.system_setting import SystemSetting
from app.notifiers.base import AlertBatch
from app.notifiers.gmail_sender import GmailNotifier

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()
_scan_lock = asyncio.Lock()


def _parse_hhmm(raw: str, fallback: time) -> time:
    try:
        parts = raw.strip().split(":")
        return time(hour=int(parts[0]), minute=int(parts[1]))
    except Exception:
        return fallback


def is_in_quiet_hours(now_local: datetime, start_str: str, end_str: str) -> bool:
    start_t = _parse_hhmm(start_str, time(1, 0))
    end_t = _parse_hhmm(end_str, time(6, 0))
    cur_t = now_local.time()
    if start_t <= end_t:
        return start_t <= cur_t < end_t
    return cur_t >= start_t or cur_t < end_t


def _build_collector(source_name: str):
    if source_name == "mock":
        return MockCollector()
    if source_name == "skyscanner":
        return SkyscannerCollector()
    return None


async def execute_campaign_scan(db: AsyncSession, campaign: Campaign) -> dict:
    setting_row = await db.get(SystemSetting, "baggage_fee_rules")
    baggage_rules = (
        setting_row.value
        if setting_row and isinstance(setting_row.value, dict)
        else DEFAULT_BAGGAGE_FEES_JPY
    )

    date_pairs = expand_dates(
        trip_type=campaign.trip_type,
        outbound_date=campaign.outbound_date,
        outbound_flex_days=campaign.outbound_flex_days,
        return_date=campaign.return_date,
        return_flex_days=campaign.return_flex_days,
    )

    now = datetime.now(timezone.utc)
    cutoff_7d = now - timedelta(days=7)
    all_offers = []
    skipped_sources: list[str] = []
    tripped_sources: list[str] = []

    for idx, src in enumerate(campaign.sources):
        source_key = src.strip().lower()
        if not await can_use_source(db, source_key, now=now):
            skipped_sources.append(source_key)
            continue

        collector = _build_collector(source_key)
        if collector is None:
            skipped_sources.append(source_key)
            continue

        if idx > 0:
            await stagger_delay(3.0, 10.0)

        try:
            offers = await collector.fetch_offers(
                origins=[o.upper() for o in campaign.origins],
                destinations=[d.upper() for d in campaign.destinations],
                date_pairs=date_pairs,
                max_stops=campaign.max_stops,
                airlines_include=[a.upper() for a in campaign.airlines_include],
                currency=campaign.currency,
            )
            await record_source_success(db, source_key, now=now)
            all_offers.extend(offers)
        except Exception as exc:
            logger.warning("Collector %s failed for campaign %s: %s", source_key, campaign.id, exc)
            _, tripped = await record_source_failure(db, source_key, pause_hours=2.0, now=now)
            if tripped:
                tripped_sources.append(source_key)

    alert_items: list[tuple[FlightCandidate, str, float | None]] = []

    for offer in all_offers:
        norm_price = normalize_price(
            base_price=offer.base_price,
            airline=offer.airline,
            has_checked_baggage=offer.has_checked_baggage,
            include_baggage=campaign.include_baggage,
            baggage_fee_rules=baggage_rules,
        )
        candidate = FlightCandidate(
            source=offer.source,
            airline=offer.airline,
            origin=offer.origin,
            destination=offer.destination,
            depart_date=offer.depart_date,
            return_date=offer.return_date,
            stops=offer.stops,
            base_price=offer.base_price,
            normalized_price=norm_price,
            booking_url=offer.booking_url,
        )

        avg_res = await db.execute(
            select(func.avg(PriceRecord.normalized_price)).where(
                PriceRecord.campaign_id == campaign.id,
                PriceRecord.origin == candidate.origin,
                PriceRecord.destination == candidate.destination,
                PriceRecord.depart_date == candidate.depart_date,
                PriceRecord.return_date == candidate.return_date,
                PriceRecord.airline == candidate.airline,
                PriceRecord.fetched_at >= cutoff_7d,
            )
        )
        avg_7d = avg_res.scalar()

        last_alert_res = await db.execute(
            select(AlertLog)
            .where(AlertLog.campaign_id == campaign.id, AlertLog.alert_key == candidate.alert_key)
            .order_by(AlertLog.sent_at.desc())
            .limit(1)
        )
        last_alert = last_alert_res.scalar_one_or_none()

        decision = evaluate_candidate(
            candidate=candidate,
            target_price=campaign.target_price,
            drop_percent_threshold=campaign.drop_percent_threshold,
            avg_7d_price=float(avg_7d) if avg_7d is not None else None,
            last_alerted_price=last_alert.alerted_price if last_alert else None,
            last_alerted_at=last_alert.sent_at if last_alert else None,
            now=now,
        )

        db.add(
            PriceRecord(
                campaign_id=campaign.id,
                source=candidate.source,
                airline=candidate.airline,
                origin=candidate.origin,
                destination=candidate.destination,
                depart_date=candidate.depart_date,
                return_date=candidate.return_date,
                stops=candidate.stops,
                base_price=candidate.base_price,
                normalized_price=candidate.normalized_price,
                booking_url=candidate.booking_url,
                fetched_at=now,
            )
        )

        if decision.should_alert:
            alert_items.append((candidate, decision.reason, decision.discount_vs_7d_pct))

    alert_items.sort(key=lambda x: x[0].normalized_price)
    top_items = alert_items[:5]
    sent_email = False

    if top_items:
        notifier = GmailNotifier()
        if notifier.is_configured():
            batch = AlertBatch(
                campaign_id=campaign.id,
                campaign_name=campaign.name,
                currency=campaign.currency,
                items=top_items,
            )
            sent_email = await notifier.send_alert(batch)

        if sent_email:
            for cand, _, _ in top_items:
                db.add(
                    AlertLog(
                        campaign_id=campaign.id,
                        alert_key=cand.alert_key,
                        alerted_price=cand.normalized_price,
                        channel="GMAIL",
                        sent_at=now,
                    )
                )

    await db.commit()
    return {
        "campaign_id": campaign.id,
        "date_pairs_count": len(date_pairs),
        "offers_collected": len(all_offers),
        "matched_alerts": len(top_items),
        "gmail_sent": sent_email,
        "skipped_sources": skipped_sources,
        "tripped_sources": tripped_sources,
    }


async def scheduled_tick() -> None:
    if _scan_lock.locked():
        return

    async with _scan_lock:
        now_utc = datetime.now(timezone.utc)
        now_local = datetime.now()
        quiet = is_in_quiet_hours(now_local, settings.quiet_hours_start, settings.quiet_hours_end)

        async with AsyncSessionLocal() as db:
            res = await db.execute(
                select(Campaign).where(Campaign.is_active.is_(True)).order_by(Campaign.id.asc())
            )
            campaigns = list(res.scalars().all())

            for camp in campaigns:
                effective_interval = 60 if quiet else max(1, camp.scan_interval_minutes)
                last_rec_res = await db.execute(
                    select(PriceRecord.fetched_at)
                    .where(PriceRecord.campaign_id == camp.id)
                    .order_by(PriceRecord.fetched_at.desc())
                    .limit(1)
                )
                last_fetched = last_rec_res.scalar_one_or_none()
                if last_fetched is not None:
                    last_dt = (
                        last_fetched
                        if last_fetched.tzinfo
                        else last_fetched.replace(tzinfo=timezone.utc)
                    )
                    if (now_utc - last_dt) < timedelta(minutes=effective_interval):
                        continue

                try:
                    await execute_campaign_scan(db, camp)
                except Exception as exc:
                    logger.exception("Scheduled scan error for campaign %s: %s", camp.id, exc)


def start_scheduler() -> None:
    if not scheduler.running:
        scheduler.add_job(
            scheduled_tick,
            trigger="interval",
            minutes=1,
            id="flight_hunter_tick",
            replace_existing=True,
        )
        scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
