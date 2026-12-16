from __future__ import annotations

from datetime import date, timedelta
from typing import Any
import httpx

from app.collectors.base import BaseCollector, FlightOffer
from app.config import settings


class SkyscannerCollector(BaseCollector):
    source_name = "skyscanner"

    async def collect(
        self,
        origin: str,
        destination: str,
        depart_date: date,
        return_date: date | None = None,
        adults: int = 1,
        currency: str = "JPY",
    ) -> list[FlightOffer]:
        if not settings.rapidapi_key:
            return []

        host = settings.rapidapi_skyscanner_host or "skyscanner-flights4.p.rapidapi.com"
        url = f"https://{host}/api/v1/roundtrip"
        headers = {
            "Content-Type": "application/json",
            "x-rapidapi-host": host,
            "x-rapidapi-key": settings.rapidapi_key,
        }

        effective_return = return_date or (depart_date + timedelta(days=7))
        locale = "ja-JP" if currency.upper() == "JPY" else "en-US"
        market = "JP" if currency.upper() == "JPY" else "US"

        payload: dict[str, Any] = {
            "adults": adults,
            "cabin": "economy",
            "currency": currency.upper(),
            "date": depart_date.isoformat(),
            "destination": destination.upper(),
            "locale": locale,
            "market": market,
            "origin": origin.upper(),
            "return_date": effective_return.isoformat(),
        }

        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        return self._parse_offers(
            data=data,
            origin=origin.upper(),
            destination=destination.upper(),
            depart_date=depart_date,
            return_date=return_date,
            currency=currency.upper(),
        )

    def _parse_offers(
        self,
        data: Any,
        origin: str,
        destination: str,
        depart_date: date,
        return_date: date | None,
        currency: str,
    ) -> list[FlightOffer]:
        offers: list[FlightOffer] = []
        items = self._extract_candidate_items(data)

        for idx, item in enumerate(items[:30]):
            if not isinstance(item, dict):
                continue
            price = self._extract_price(item)
            if price is None or price <= 0:
                continue

            airline = (
                item.get("airline")
                or item.get("carrier")
                or item.get("airline_name")
                or self._nested_str(item, ("legs", 0, "carriers", "marketing", 0, "name"))
                or "SKY"
            )
            stops = self._extract_stops(item)
            booking_url = (
                item.get("deep_link")
                or item.get("url")
                or item.get("deeplink")
                or "https://www.skyscanner.net"
            )

            offers.append(
                FlightOffer(
                    source=self.source_name,
                    airline=str(airline)[:64],
                    flight_number=f"SKY-{idx + 1}",
                    origin=origin,
                    destination=destination,
                    depart_date=depart_date,
                    return_date=return_date,
                    price=float(price),
                    currency=currency,
                    stops=stops,
                    baggage_included=False,
                    booking_url=str(booking_url),
                )
            )

        return offers

    def _extract_candidate_items(self, data: Any) -> list[Any]:
        if isinstance(data, list):
            return data
        if not isinstance(data, dict):
            return []

        for path in [
            ("data", "itineraries"),
            ("data", "flights"),
            ("data", "results"),
            ("itineraries",),
            ("flights",),
            ("results",),
            ("data",),
        ]:
            cur: Any = data
            ok = True
            for k in path:
                if isinstance(cur, dict) and k in cur:
                    cur = cur[k]
                else:
                    ok = False
                    break
            if ok and isinstance(cur, list):
                return cur
        return []

    def _extract_price(self, item: dict[str, Any]) -> float | None:
        for key in ("price", "min_price", "fare", "amount"):
            val = item.get(key)
            if isinstance(val, (int, float)):
                return float(val)
            if isinstance(val, dict):
                for sub in ("raw", "amount", "value", "price"):
                    if isinstance(val.get(sub), (int, float)):
                        return float(val[sub])
        return None

    def _extract_stops(self, item: dict[str, Any]) -> int:
        for key in ("stops", "stop_count", "num_stops"):
            val = item.get(key)
            if isinstance(val, int):
                return max(0, val)
        legs = item.get("legs")
        if isinstance(legs, list) and legs and isinstance(legs[0], dict):
            sc = legs[0].get("stopCount") or legs[0].get("stops")
            if isinstance(sc, int):
                return max(0, sc)
        return 0

    def _nested_str(self, obj: Any, keys: tuple[Any, ...]) -> str | None:
        cur = obj
        for k in keys:
            if isinstance(k, int):
                if isinstance(cur, list) and 0 <= k < len(cur):
                    cur = cur[k]
                else:
                    return None
            else:
                if isinstance(cur, dict) and k in cur:
                    cur = cur[k]
                else:
                    return None
        return str(cur) if isinstance(cur, (str, int, float)) and cur != "" else None
