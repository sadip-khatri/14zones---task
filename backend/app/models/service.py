from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Service(TimestampMixin, Base):
    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint("price >= 0", name="price_non_negative"),
        CheckConstraint("duration_minutes > 0", name="duration_positive"),
        CheckConstraint("max_bookings_per_slot >= 1", name="capacity_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    # How many customers may book the exact same start time (e.g. a salon with 3 stylists).
    max_bookings_per_slot: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    # `is_active=False` is a soft delete: hidden from customers, history preserved.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    # `is_available=False` keeps the service visible but temporarily not bookable.
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    bookings = relationship("Booking", back_populates="service", passive_deletes=True)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Service id={self.id} name={self.name!r}>"
