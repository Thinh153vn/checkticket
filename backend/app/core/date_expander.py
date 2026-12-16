from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class DatePair:
    depart_date: date
    return_date: date | None


def expand_dates(
    trip_type: str,
    outbound_date: date,
    outbound_flex_days: int,
    return_date: date | None,
    return_flex_days: int,
    min_date: date | None = None,
) -> list[DatePair]:
    today = min_date or date.today()
    out_flex = max(0, outbound_flex_days)
    ret_flex = max(0, return_flex_days)

    outbound_candidates: list[date] = []
    for delta in range(-out_flex, out_flex + 1):
        d = outbound_date + timedelta(days=delta)
        if d >= today and d not in outbound_candidates:
            outbound_candidates.append(d)
    outbound_candidates.sort()

    if trip_type == "ONE_WAY" or return_date is None:
        return [DatePair(depart_date=d, return_date=None) for d in outbound_candidates]

    return_candidates: list[date] = []
    for delta in range(-ret_flex, ret_flex + 1):
        d = return_date + timedelta(days=delta)
        if d >= today and d not in return_candidates:
            return_candidates.append(d)
    return_candidates.sort()

    pairs: list[DatePair] = []
    for dep in outbound_candidates:
        for ret in return_candidates:
            if ret >= dep:
                pairs.append(DatePair(depart_date=dep, return_date=ret))
    return pairs
