from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RFQBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    reference_id: str = Field(..., min_length=1, max_length=64)
    bid_start_time: datetime
    initial_closing_time: datetime
    forced_closing_time: datetime
    pickup_date: datetime
    trigger_window_x: int = Field(
        default=5, ge=1, description="Trigger window in minutes"
    )
    extension_duration_y: int = Field(
        default=5, ge=1, description="Extension duration in minutes"
    )
    trigger_on_bid: bool = True
    trigger_on_rank_change: bool = True
    trigger_on_l1_change: bool = True

    @field_validator("initial_closing_time")
    @classmethod
    def validate_initial_closing(cls, v: datetime, info) -> datetime:
        start_time = info.data.get("bid_start_time")
        if start_time and v <= start_time:
            raise ValueError("initial_closing_time must be after bid_start_time")
        return v

    @field_validator("forced_closing_time")
    @classmethod
    def validate_forced_closing(cls, v: datetime, info) -> datetime:
        closing = info.data.get("initial_closing_time")
        if closing and v < closing:
            raise ValueError(
                "forced_closing_time cannot be earlier than initial_closing_time"
            )
        return v


class RFQCreate(RFQBase):
    pass


class RFQUpdate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    bid_start_time: datetime
    initial_closing_time: datetime
    forced_closing_time: datetime
    pickup_date: datetime
    trigger_window_x: int = Field(
        default=5, ge=1, description="Trigger window in minutes"
    )
    extension_duration_y: int = Field(
        default=5, ge=1, description="Extension duration in minutes"
    )
    trigger_on_bid: bool = True
    trigger_on_rank_change: bool = True
    trigger_on_l1_change: bool = True

    @field_validator("initial_closing_time")
    @classmethod
    def validate_initial_closing(cls, v: datetime, info) -> datetime:
        start_time = info.data.get("bid_start_time")
        if start_time and v <= start_time:
            raise ValueError("initial_closing_time must be after bid_start_time")
        return v

    @field_validator("forced_closing_time")
    @classmethod
    def validate_forced_closing(cls, v: datetime, info) -> datetime:
        closing = info.data.get("initial_closing_time")
        if closing and v <= closing:
            raise ValueError(
                "forced_closing_time must be strictly later than initial_closing_time"
            )
        return v


class RFQSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reference_id: str
    name: str
    status: str
    bid_start_time: datetime
    initial_closing_time: datetime
    current_closing_time: datetime
    forced_closing_time: datetime
    pickup_date: datetime
    trigger_window_x: int
    extension_duration_y: int
    trigger_on_bid: bool
    trigger_on_rank_change: bool
    trigger_on_l1_change: bool
    current_lowest_bid: Decimal | None = None
    current_l1_supplier: str | None = None
    total_bids_count: int = 0
    created_at: datetime


class SupplierRank(BaseModel):
    rank: int
    rank_label: str  # "L1", "L2", "L3", etc.
    supplier_name: str
    total_quote: Decimal
    freight_charges: Decimal
    origin_charges: Decimal
    destination_charges: Decimal
    transit_time_days: int
    submitted_at: datetime


class BidOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rfq_id: int
    supplier_name: str
    freight_charges: Decimal
    origin_charges: Decimal
    destination_charges: Decimal
    total_quote: Decimal
    transit_time_days: int
    quote_validity_date: datetime
    created_at: datetime


class ActivityLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rfq_id: int
    event_type: str
    summary: str
    details: str | None = None
    created_at: datetime


class RFQDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reference_id: str
    name: str
    status: str
    bid_start_time: datetime
    initial_closing_time: datetime
    current_closing_time: datetime
    forced_closing_time: datetime
    pickup_date: datetime
    trigger_window_x: int
    extension_duration_y: int
    trigger_on_bid: bool
    trigger_on_rank_change: bool
    trigger_on_l1_change: bool
    current_lowest_bid: Decimal | None = None
    current_l1_supplier: str | None = None
    rankings: list[SupplierRank] = []
    bids: list[BidOut] = []
    activity_logs: list[ActivityLogOut] = []
    created_at: datetime
