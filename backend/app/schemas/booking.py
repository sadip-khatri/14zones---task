from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field, field_validator

from app.models.enums import BookingStatus
from app.schemas.common import ORMModel
from app.schemas.service import ServiceBrief
from app.schemas.user import UserBrief, validate_phone

BookingSortField = Literal["scheduled_at", "created_at", "total_price", "status"]


class BookingCreate(BaseModel):
    service_id: int = Field(gt=0)
    # Must carry a UTC offset (e.g. 2026-12-10T10:00:00+05:45 or ...Z); naive values are rejected.
    scheduled_at: AwareDatetime
    contact_phone: str = Field(min_length=1, max_length=30)
    address: str | None = Field(None, max_length=255)
    notes: str | None = Field(None, max_length=2000)

    @field_validator("contact_phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        cleaned = validate_phone(v)
        if cleaned is None:
            raise ValueError("Contact phone is required")
        return cleaned

    @field_validator("address", "notes")
    @classmethod
    def _blank_to_none(cls, v: str | None) -> str | None:
        return v.strip() or None if v else None


class BookingStatusUpdate(BaseModel):
    status: BookingStatus
    note: str | None = Field(None, max_length=500)


class BookingCancel(BaseModel):
    reason: str | None = Field(None, max_length=500)


class StatusHistoryOut(ORMModel):
    id: int
    from_status: BookingStatus | None
    to_status: BookingStatus
    note: str | None
    changed_by_id: int | None
    created_at: datetime


class BookingOut(ORMModel):
    id: int
    status: BookingStatus
    scheduled_at: datetime
    contact_phone: str
    address: str | None
    notes: str | None
    total_price: Decimal
    created_at: datetime
    updated_at: datetime
    service: ServiceBrief
    customer: UserBrief = Field(validation_alias="user")
    # Statuses the *admin* may move this booking to next (drives the UI buttons).
    allowed_next_statuses: list[BookingStatus] = []
    # Whether the *current customer* may cancel it right now.
    can_cancel: bool = False


class BookingDetailOut(BookingOut):
    history: list[StatusHistoryOut] = []


class BookingSummary(BaseModel):
    """Customer dashboard numbers."""

    total: int
    by_status: dict[str, int]
    upcoming: list[BookingOut]


class AdminStats(BaseModel):
    total_bookings: int
    by_status: dict[str, int]
    revenue_completed: Decimal
    revenue_pipeline: Decimal  # pending + confirmed + in progress
    active_services: int
    total_customers: int
    bookings_today: int
