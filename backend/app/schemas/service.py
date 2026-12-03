from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.schemas.common import ORMModel

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=150)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
Price = Annotated[Decimal, Field(ge=0, le=Decimal("99999999.99"), max_digits=10, decimal_places=2)]

ServiceSortField = Literal["created_at", "name", "price", "duration_minutes"]


class ServiceBase(BaseModel):
    name: Name
    description: str = Field("", max_length=5000)
    category: Category
    price: Price
    duration_minutes: int = Field(gt=0, le=24 * 60)
    max_bookings_per_slot: int = Field(1, ge=1, le=1000)
    is_available: bool = True


class ServiceCreate(ServiceBase):
    pass


class ServiceUpdate(BaseModel):
    """PATCH semantics: only the fields sent are changed."""

    name: Name | None = None
    description: str | None = Field(None, max_length=5000)
    category: Category | None = None
    price: Price | None = None
    duration_minutes: int | None = Field(None, gt=0, le=24 * 60)
    max_bookings_per_slot: int | None = Field(None, ge=1, le=1000)
    is_available: bool | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def _no_nulls_for_required_fields(self) -> "ServiceUpdate":
        for field in (
            "name",
            "description",
            "category",
            "price",
            "duration_minutes",
            "max_bookings_per_slot",
            "is_available",
            "is_active",
        ):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ServiceOut(ORMModel):
    id: int
    name: str
    description: str
    category: str
    price: Decimal
    duration_minutes: int
    max_bookings_per_slot: int
    is_active: bool
    is_available: bool
    created_at: datetime
    updated_at: datetime


class ServiceBrief(ORMModel):
    id: int
    name: str
    category: str
    duration_minutes: int
