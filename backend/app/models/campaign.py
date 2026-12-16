from datetime import date, datetime
from sqlalchemy import Boolean, Date, DateTime, Float, Integer, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    origins: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    destinations: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    trip_type: Mapped[str] = mapped_column(String(20), default="ROUND_TRIP", nullable=False)
    outbound_date: Mapped[date] = mapped_column(Date, nullable=False)
    outbound_flex_days: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    return_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    return_flex_days: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    max_stops: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    airlines_include: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    include_baggage: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    target_price: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="JPY", nullable=False)
    drop_percent_threshold: Mapped[float] = mapped_column(Float, default=15.0, nullable=False)
    sources: Mapped[list[str]] = mapped_column(JSON, default=lambda: ["skyscanner"], nullable=False)
    scan_interval_minutes: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
