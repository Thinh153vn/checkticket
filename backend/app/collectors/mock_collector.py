import random
from app.collectors.base import BaseCollector, RawFlightOffer
from app.core.date_expander import DatePair


class MockCollector(BaseCollector):
    source_name = "mock"

    async def fetch_offers(
        self,
        origins: list[str],
        destinations: list[str],
        date_pairs: list[DatePair],
        max_stops: int,
        airlines_include: list[str],
        currency: str,
    ) -> list[RawFlightOffer]:
        airlines = airlines_include or ["NH", "VN", "VJ"]
        offers: list[RawFlightOffer] = []

        for orig in origins:
            for dest in destinations:
                for pair in date_pairs:
                    for airline in airlines:
                        stops = 0 if airline in ("NH", "VN") else random.choice([0, 1])
                        if stops > max_stops:
                            continue

                        if currency.upper() == "VND":
                            base = float(random.randint(6_500_000, 14_500_000))
                        else:
                            base = float(random.randint(42_000, 95_000))

                        has_bag = airline not in ("VJ", "NQ")
                        url = f"https://example.com/book?from={orig}&to={dest}&dep={pair.depart_date.isoformat()}"
                        offers.append(
                            RawFlightOffer(
                                source=self.source_name,
                                airline=airline,
                                origin=orig,
                                destination=dest,
                                depart_date=pair.depart_date,
                                return_date=pair.return_date,
                                stops=stops,
                                base_price=base,
                                has_checked_baggage=has_bag,
                                booking_url=url,
                            )
                        )
        return offers
