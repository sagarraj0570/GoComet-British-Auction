from datetime import UTC, datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

if TYPE_CHECKING:
    from app.models.activity_log import ActivityLog
    from app.models.bid import Bid


class RFQStatus(str, Enum):
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"
    FORCE_CLOSED = "FORCE_CLOSED"


class RFQ(Base):
    __tablename__ = "rfqs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    reference_id: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    # Timing
    bid_start_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    initial_closing_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    current_closing_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    forced_closing_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    pickup_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    # Extension Configuration
    trigger_window_x: Mapped[int] = mapped_column(
        Integer, default=5, nullable=False
    )  # minutes
    extension_duration_y: Mapped[int] = mapped_column(
        Integer, default=5, nullable=False
    )  # minutes
    trigger_on_bid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trigger_on_rank_change: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    trigger_on_l1_change: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(32), default=RFQStatus.ACTIVE.value, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

    # Relationships
    bids: Mapped[list["Bid"]] = relationship(
        "Bid",
        back_populates="rfq",
        cascade="all, delete-orphan",
        order_by="Bid.created_at.desc()",
    )
    activity_logs: Mapped[list["ActivityLog"]] = relationship(
        "ActivityLog",
        back_populates="rfq",
        cascade="all, delete-orphan",
        order_by="ActivityLog.created_at.desc()",
    )
