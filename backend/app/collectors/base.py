from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from app.core.date_expander import DatePair


@dataclass
class RawFlightOffer:
    source: str
    airline: str
    origin: str
    destination: str
    depart_date: date
    return_date: date | None
    stops: int
    base_price: float
    has_checked_baggage: bool
    booking_url: str


class BaseCollector(ABC):
    source_name: str = "base"

    @abstractmethod
    async def fetch_offers(
        self,
        origins: list[str],
        destinations: list[str],
        date_pairs: list[DatePair],
        max_stops: int,
        airlines_include: list[str],
        currency: str,
    ) -> list[RawFlightOffer]:
        raise NotImplementedError
