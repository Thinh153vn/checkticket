from datetime import date, datetime
from sqlalchemy import Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class PriceRecord(Base):
    __tablename__ = "price_records"
    __table_args__ = (Index("ix_price_records_campaign_fetched", "campaign_id", "fetched_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False
    )
    source: Mapped[str] = mapped_column(String(40), nullable=False)
    airline: Mapped[str] = mapped_column(String(20), nullable=False)
    origin: Mapped[str] = mapped_column(String(10), nullable=False)
    destination: Mapped[str] = mapped_column(String(10), nullable=False)
    depart_date: Mapped[date] = mapped_column(Date, nullable=False)
    return_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    stops: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    base_price: Mapped[float] = mapped_column(Float, nullable=False)
    normalized_price: Mapped[float] = mapped_column(Float, nullable=False)
    booking_url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True, nullable=False)
