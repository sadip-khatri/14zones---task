from typing import Annotated

from fastapi import APIRouter, Body, Query, status

from app.api.deps import CurrentUser, CustomerUser, DbSession
from app.core.exceptions import NotFoundError
from app.models import BookingStatus, UserRole
from app.schemas.booking import (
    BookingCancel,
    BookingCreate,
    BookingDetailOut,
    BookingOut,
    BookingSortField,
    BookingSummary,
)
from app.schemas.common import Page, Pagination, SortOrder
from app.usecases import bookings as booking_usecase

router = APIRouter(prefix="/bookings", tags=["Bookings"])


@router.post(
    "",
    response_model=BookingDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a booking (customer)",
)
def create_booking(data: BookingCreate, db: DbSession, user: CustomerUser):
    booking = booking_usecase.create_booking(db, user, data)
    return booking_usecase.to_out(booking, detail=True)


@router.get("", response_model=Page[BookingOut], summary="List my bookings")
def list_my_bookings(
    db: DbSession,
    user: CurrentUser,
    params: Pagination,
    status_: Annotated[BookingStatus | None, Query(alias="status")] = None,
    date_from: Annotated[str | None, Query(description="YYYY-MM-DD or ISO datetime (inclusive)")] = None,
    date_to: Annotated[str | None, Query(description="YYYY-MM-DD (whole day) or ISO datetime (inclusive)")] = None,
    sort_by: BookingSortField = "scheduled_at",
    order: SortOrder = "desc",
):
    return booking_usecase.list_bookings(
        db,
        params,
        owner_id=user.id,
        status=status_,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        order=order,
    )


# NOTE: declared before "/{booking_id}" so "summary" is not parsed as an id.
@router.get("/summary", response_model=BookingSummary, summary="My booking counts and upcoming bookings")
def my_summary(db: DbSession, user: CurrentUser):
    return booking_usecase.customer_summary(db, user)


@router.get("/{booking_id}", response_model=BookingDetailOut, summary="Get a booking (owner or admin)")
def get_booking(booking_id: int, db: DbSession, user: CurrentUser):
    is_admin = user.role == UserRole.ADMIN.value
    try:
        booking = booking_usecase.get_booking_or_404(db, booking_id, owner_id=None if is_admin else user.id)
    except NotFoundError:
        raise  # other customers' bookings are reported as 404 so ids can't be probed
    return booking_usecase.to_out(booking, detail=True)


@router.post(
    "/{booking_id}/cancel",
    response_model=BookingDetailOut,
    summary="Cancel my booking",
    description="Allowed while the booking is PENDING or CONFIRMED and starts more than the configured "
    "cancellation cut-off (default 2 hours) from now.",
)
def cancel_booking(
    booking_id: int,
    db: DbSession,
    user: CurrentUser,
    body: Annotated[BookingCancel | None, Body()] = None,
):
    booking = booking_usecase.cancel_booking(db, user, booking_id, body.reason if body else None)
    return booking_usecase.to_out(booking, detail=True)
