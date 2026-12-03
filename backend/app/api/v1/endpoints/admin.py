from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import AdminUser, DbSession
from app.models import BookingStatus
from app.schemas.booking import (
    AdminStats,
    BookingDetailOut,
    BookingOut,
    BookingSortField,
    BookingStatusUpdate,
)
from app.schemas.common import Page, Pagination, SortOrder
from app.usecases import bookings as booking_usecase

# Every route here requires the ADMIN role (enforced per-route via AdminUser).
router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/stats", response_model=AdminStats, summary="Dashboard numbers")
def stats(db: DbSession, _: AdminUser):
    return booking_usecase.admin_stats(db)


@router.get("/bookings", response_model=Page[BookingOut], summary="List all bookings")
def list_all_bookings(
    db: DbSession,
    _: AdminUser,
    params: Pagination,
    status_: Annotated[BookingStatus | None, Query(alias="status")] = None,
    date_from: Annotated[str | None, Query(description="YYYY-MM-DD or ISO datetime (inclusive)")] = None,
    date_to: Annotated[str | None, Query(description="YYYY-MM-DD (whole day) or ISO datetime (inclusive)")] = None,
    service_id: Annotated[int | None, Query(gt=0)] = None,
    customer_id: Annotated[int | None, Query(gt=0)] = None,
    q: Annotated[str | None, Query(description="Search customer name/email or service name", max_length=100)] = None,
    sort_by: BookingSortField = "scheduled_at",
    order: SortOrder = "desc",
):
    return booking_usecase.list_bookings(
        db,
        params,
        status=status_,
        date_from=date_from,
        date_to=date_to,
        service_id=service_id,
        customer_id=customer_id,
        q=q,
        sort_by=sort_by,
        order=order,
    )


@router.get("/bookings/{booking_id}", response_model=BookingDetailOut, summary="Get any booking with its history")
def get_any_booking(booking_id: int, db: DbSession, _: AdminUser):
    return booking_usecase.to_out(booking_usecase.get_booking_or_404(db, booking_id), detail=True)


@router.patch(
    "/bookings/{booking_id}/status",
    response_model=BookingDetailOut,
    summary="Update a booking's status",
    description="Only valid transitions are accepted: PENDING→CONFIRMED|CANCELLED, CONFIRMED→IN_PROGRESS|CANCELLED, "
    "IN_PROGRESS→COMPLETED. COMPLETED and CANCELLED are final. Invalid moves return 409.",
)
def update_booking_status(booking_id: int, data: BookingStatusUpdate, db: DbSession, admin: AdminUser):
    booking = booking_usecase.admin_update_status(db, admin, booking_id, data.status, data.note)
    return booking_usecase.to_out(booking, detail=True)
