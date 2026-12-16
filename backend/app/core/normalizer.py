DEFAULT_BAGGAGE_FEES_JPY: dict[str, float] = {
    "VJ": 4500.0,
    "NQ": 4000.0,
    "NH": 0.0,
    "VN": 0.0,
    "JL": 0.0,
}


def normalize_price(
    base_price: float,
    airline: str,
    has_checked_baggage: bool,
    include_baggage: bool,
    baggage_fee_rules: dict[str, float] | None = None,
) -> float:
    if not include_baggage or has_checked_baggage:
        return round(float(base_price), 2)

    rules = baggage_fee_rules if baggage_fee_rules is not None else DEFAULT_BAGGAGE_FEES_JPY
    fee = float(rules.get(airline.upper(), 0.0))
    return round(float(base_price) + max(0.0, fee), 2)
