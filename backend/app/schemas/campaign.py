from datetime import date, datetime
from pydantic import BaseModel, Field


class CampaignCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    is_active: bool = True
    origins: list[str] = Field(..., min_length=1)
    destinations: list[str] = Field(..., min_length=1)
    trip_type: str = "ROUND_TRIP"
    outbound_date: date
    outbound_flex_days: int = Field(default=2, ge=0, le=7)
    return_date: date | None = None
    return_flex_days: int = Field(default=2, ge=0, le=7)
    max_stops: int = Field(default=1, ge=0, le=3)
    airlines_include: list[str] = Field(default_factory=list)
    include_baggage: bool = True
    target_price: float = Field(..., gt=0)
    currency: str = "JPY"
    drop_percent_threshold: float = Field(default=15.0, ge=0, le=90)
    sources: list[str] = Field(default_factory=lambda: ["mock"])
    scan_interval_minutes: int = Field(default=20, ge=1, le=1440)


class CampaignUpdate(BaseModel):
    name: str | None = None
    is_active: bool | None = None
    origins: list[str] | None = None
    destinations: list[str] | None = None
    trip_type: str | None = None
    outbound_date: date | None = None
    outbound_flex_days: int | None = Field(default=None, ge=0, le=7)
    return_date: date | None = None
    return_flex_days: int | None = Field(default=None, ge=0, le=7)
    max_stops: int | None = Field(default=None, ge=0, le=3)
    airlines_include: list[str] | None = None
    include_baggage: bool | None = None
    target_price: float | None = Field(default=None, gt=0)
    currency: str | None = None
    drop_percent_threshold: float | None = Field(default=None, ge=0, le=90)
    sources: list[str] | None = None
    scan_interval_minutes: int | None = Field(default=None, ge=1, le=1440)


class CampaignOut(CampaignCreate):
    id: int
    created_at: datetime

    model_config = {"from_attributes": True}


class PriceRecordOut(BaseModel):
    id: int
    campaign_id: int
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
    fetched_at: datetime

    model_config = {"from_attributes": True}


class SourceHealthOut(BaseModel):
    source: str
    status: str
    consecutive_failures: int
    paused_until: datetime | None
    last_success_at: datetime | None

    model_config = {"from_attributes": True}


class TestGmailRequest(BaseModel):
    recipient: str | None = None
