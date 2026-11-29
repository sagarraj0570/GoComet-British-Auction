from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class BidCreate(BaseModel):
    supplier_name: str = Field(..., min_length=1, max_length=255)
    freight_charges: Decimal = Field(..., ge=0, description="Base freight charge")
    origin_charges: Decimal = Field(
        ..., ge=0, description="Origin terminal / pickup charges"
    )
    destination_charges: Decimal = Field(
        ..., ge=0, description="Destination terminal / delivery charges"
    )
    transit_time_days: int = Field(
        ..., ge=1, description="Estimated transit time in days"
    )
    quote_validity_date: datetime = Field(
        ..., description="Date until which quote is valid"
    )


class BidSubmissionResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    success: bool
    message: str
    bid: BidCreate
    total_quote: Decimal
    current_rank: str
    is_l1: bool
    auction_extended: bool
    extension_minutes: int = 0
    new_closing_time: datetime
