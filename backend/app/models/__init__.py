"""Import every model so `Base.metadata` is complete (needed by Alembic and tests)."""

from app.models.booking import Booking, BookingStatusHistory
from app.models.enums import BookingStatus, UserRole
from app.models.service import Service
from app.models.user import User

__all__ = ["Booking", "BookingStatus", "BookingStatusHistory", "Service", "User", "UserRole"]
