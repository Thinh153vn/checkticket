from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone


@dataclass
class FlightCandidate:
    source: str
    airline: str
    origin: str
    destination: str
    depart_date: date
    return_date: date | None
    stops: int
    base_price: float
    normalized_price: float
    booking_url: str

    @property
    def alert_key(self) -> str:
        ret_str = self.return_date.isoformat() if self.return_date else "ONEWAY"
        return f"{self.origin}-{self.destination}_{self.depart_date.isoformat()}_{ret_str}_{self.airline}"


@dataclass
class AlertDecision:
    should_alert: bool
    reason: str
    avg_7d_price: float | None
    discount_vs_7d_pct: float | None


def evaluate_candidate(
    candidate: FlightCandidate,
    target_price: float,
    drop_percent_threshold: float,
    avg_7d_price: float | None,
    last_alerted_price: float | None,
    last_alerted_at: datetime | None,
    now: datetime | None = None,
) -> AlertDecision:
    current_time = now or datetime.now(timezone.utc)
    price = candidate.normalized_price

    discount_pct: float | None = None
    hit_drop_pct = False
    if avg_7d_price and avg_7d_price > 0:
        discount_pct = round(((avg_7d_price - price) / avg_7d_price) * 100.0, 2)
        threshold_price = avg_7d_price * (1.0 - max(0.0, drop_percent_threshold) / 100.0)
        hit_drop_pct = price <= threshold_price

    hit_target = price <= target_price
    if not (hit_target or hit_drop_pct):
        return AlertDecision(False, "NOT_IN_THRESHOLD", avg_7d_price, discount_pct)

    reasons: list[str] = []
    if hit_target:
        reasons.append(f"<= target ({target_price})")
    if hit_drop_pct and discount_pct is not None:
        reasons.append(f"drop {discount_pct}% vs 7d avg")
    reason_text = " & ".join(reasons)

    if last_alerted_price is None or last_alerted_at is None:
        return AlertDecision(True, f"FIRST_ALERT: {reason_text}", avg_7d_price, discount_pct)

    # Đảm bảo timezone-aware khi so sánh
    last_dt = last_alerted_at if last_alerted_at.tzinfo else last_alerted_at.replace(tzinfo=timezone.utc)
    elapsed = current_time - last_dt
    cheaper_by_5pct = price <= last_alerted_price * 0.95
    cooldown_passed = elapsed >= timedelta(hours=24)

    if cheaper_by_5pct:
        return AlertDecision(True, f"DEEPER_DROP_5PCT: {reason_text}", avg_7d_price, discount_pct)
    if cooldown_passed:
        return AlertDecision(True, f"COOLDOWN_24H: {reason_text}", avg_7d_price, discount_pct)

    return AlertDecision(False, "SUPPRESSED_DUPLICATE", avg_7d_price, discount_pct)
