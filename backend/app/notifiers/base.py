from dataclasses import dataclass
from app.core.evaluator import FlightCandidate


@dataclass
class AlertBatch:
    campaign_id: int
    campaign_name: str
    currency: str
    items: list[tuple[FlightCandidate, str, float | None]]


class BaseNotifier:
    async def send_alert(self, batch: AlertBatch) -> bool:
        raise NotImplementedError

    async def send_test_email(self, recipient: str) -> bool:
        raise NotImplementedError
