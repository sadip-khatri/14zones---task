"""Booking use cases. Each public function is one transaction."""

import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import settings
from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.domain.booking_rules import (
    can_transition,
    customer_cancellation_problem,
    is_on_slot_boundary,
    next_statuses,
)
from app.models import Booking, BookingStatus, BookingStatusHistory, Service, User, UserRole
from app.schemas.booking import (
    AdminStats,
    BookingCreate,
    BookingDetailOut,
    BookingOut,
    BookingSortField,
    BookingSummary,
)
from app.schemas.common import Page, PaginationParams, SortOrder
from app.usecases._helpers import date_range_criteria, ilike_contains, order_clause, paginate

logger = logging.getLogger(__name__)

SORT_MAP = {
    "scheduled_at": Booking.scheduled_at,
    "created_at": Booking.created_at,
    "total_price": Booking.total_price,
    "status": Booking.status,
}

# Statuses that still hold a place in a slot.
ACTIVE_STATUSES = [s.value for s in BookingStatus if s is not BookingStatus.CANCELLED]
PIPELINE_STATUSES = [BookingStatus.PENDING.value, BookingStatus.CONFIRMED.value, BookingStatus.IN_PROGRESS.value]


def _now() -> datetime:
    return datetime.now(UTC)


# --------------------------------------------------------------------------- serialisation
def to_out(booking: Booking, *, detail: bool = False) -> BookingOut:
    out = (BookingDetailOut if detail else BookingOut).model_validate(booking)
    status = BookingStatus(booking.status)
    out.allowed_next_statuses = next_statuses(status)
    out.can_cancel = (
        customer_cancellation_problem(status, booking.scheduled_at, _now(), settings.CANCELLATION_CUTOFF_HOURS) is None
    )
    return out


# --------------------------------------------------------------------------- queries
def _base_query():
    # joinedload (many-to-one) avoids N+1 when rendering lists.
    return select(Booking).options(joinedload(Booking.service), joinedload(Booking.user))


def get_booking_or_404(db: Session, booking_id: int, *, owner_id: int | None = None) -> Booking:
    """Load a booking with everything the detail view needs.

    `owner_id` scopes the lookup to one customer; another customer's booking is reported as
    404 (not 403) so IDs can't be probed.
    """
    stmt = _base_query().options(selectinload(Booking.history)).where(Booking.id == booking_id)
    if owner_id is not None:
        stmt = stmt.where(Booking.user_id == owner_id)
    booking = db.scalars(stmt).unique().one_or_none()
    if booking is None:
        raise NotFoundError("Booking not found", code="booking_not_found")
    return booking


def list_bookings(
    db: Session,
    params: PaginationParams,
    *,
    owner_id: int | None = None,
    status: BookingStatus | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    service_id: int | None = None,
    customer_id: int | None = None,
    q: str | None = None,
    sort_by: BookingSortField = "scheduled_at",
    order: SortOrder = "desc",
) -> Page[BookingOut]:
    stmt = _base_query()
    if owner_id is not None:
        stmt = stmt.where(Booking.user_id == owner_id)
    if status:
        stmt = stmt.where(Booking.status == status.value)
    if service_id:
        stmt = stmt.where(Booking.service_id == service_id)
    if customer_id:
        stmt = stmt.where(Booking.user_id == customer_id)
    for criterion in date_range_criteria(Booking.scheduled_at, date_from, date_to):
        stmt = stmt.where(criterion)
    if q and q.strip():
        term = q.strip()
        stmt = (
            stmt.join(Booking.user)
            .join(Booking.service)
            .where(
                ilike_contains(User.full_name, term)
                | ilike_contains(User.email, term)
                | ilike_contains(Service.name, term)
            )
        )
    stmt = stmt.order_by(*order_clause(SORT_MAP, sort_by, order, Booking.id))
    rows, total = paginate(db, stmt, params)
    return Page.build([to_out(b) for b in rows], total, params)


# --------------------------------------------------------------------------- commands
def create_booking(db: Session, user: User, data: BookingCreate) -> Booking:
    now = _now()
    scheduled_at = data.scheduled_at.astimezone(UTC)

    if not is_on_slot_boundary(scheduled_at, settings.BOOKING_SLOT_MINUTES):
        raise BusinessRuleError(
            f"Bookings must start on a {settings.BOOKING_SLOT_MINUTES}-minute boundary (e.g. 10:00, 10:15)",
            code="invalid_slot",
        )
    if scheduled_at < now + timedelta(minutes=settings.BOOKING_MIN_LEAD_MINUTES):
        raise BusinessRuleError(
            f"Bookings must be made at least {settings.BOOKING_MIN_LEAD_MINUTES} minutes in advance",
            code="booking_in_past",
        )
    if scheduled_at > now + timedelta(days=settings.BOOKING_MAX_ADVANCE_DAYS):
        raise BusinessRuleError(
            f"Bookings can be made at most {settings.BOOKING_MAX_ADVANCE_DAYS} days ahead",
            code="booking_too_far",
        )

    # Lock the service row so two concurrent requests can't both take the last place in a slot.
    # (`FOR UPDATE` on PostgreSQL; a no-op on SQLite, which serialises writers anyway.)
    service = db.scalars(select(Service).where(Service.id == data.service_id).with_for_update()).one_or_none()
    if service is None or not service.is_active:
        raise NotFoundError("Service not found", code="service_not_found")
    if not service.is_available:
        raise ConflictError("This service is currently not available for booking", code="service_unavailable")

    same_slot = (Booking.service_id == service.id) & (Booking.scheduled_at == scheduled_at)
    active = Booking.status.in_(ACTIVE_STATUSES)

    if db.scalar(select(func.count()).where(same_slot, active, Booking.user_id == user.id)):
        raise ConflictError("You already have a booking for this service at that time", code="duplicate_booking")

    taken = db.scalar(select(func.count()).where(same_slot, active)) or 0
    if taken >= service.max_bookings_per_slot:
        raise ConflictError("That time slot is fully booked. Please choose another time.", code="slot_full")

    booking = Booking(
        user_id=user.id,
        service_id=service.id,
        scheduled_at=scheduled_at,
        status=BookingStatus.PENDING.value,
        contact_phone=data.contact_phone,
        address=data.address,
        notes=data.notes,
        total_price=service.price,
    )
    db.add(booking)
    db.flush()  # get booking.id inside the same transaction
    db.add(
        BookingStatusHistory(
            booking_id=booking.id, from_status=None, to_status=BookingStatus.PENDING.value, changed_by_id=user.id
        )
    )
    db.commit()
    logger.info("Booking created id=%s user=%s service=%s at=%s", booking.id, user.id, service.id, scheduled_at)
    return get_booking_or_404(db, booking.id)


def _lock_booking(db: Session, booking_id: int, owner_id: int | None = None) -> Booking:
    stmt = select(Booking).where(Booking.id == booking_id).with_for_update()
    if owner_id is not None:
        stmt = stmt.where(Booking.user_id == owner_id)
    booking = db.scalars(stmt).one_or_none()
    if booking is None:
        raise NotFoundError("Booking not found", code="booking_not_found")
    return booking


def _transition(db: Session, booking: Booking, target: BookingStatus, actor: User, note: str | None) -> None:
    current = BookingStatus(booking.status)
    if not can_transition(current, target):
        allowed = [s.value for s in next_statuses(current)]
        hint = f"Allowed next statuses: {', '.join(allowed)}" if allowed else "This booking is final"
        raise ConflictError(
            f"Cannot change a booking from {current.value} to {target.value}. {hint}.",
            code="invalid_status_transition",
            details={"current": current.value, "requested": target.value, "allowed": allowed},
        )
    booking.status = target.value
    db.add(
        BookingStatusHistory(
            booking_id=booking.id,
            from_status=current.value,
            to_status=target.value,
            changed_by_id=actor.id,
            note=note,
        )
    )


def cancel_booking(db: Session, user: User, booking_id: int, reason: str | None = None) -> Booking:
    booking = _lock_booking(db, booking_id, owner_id=user.id)
    status = BookingStatus(booking.status)
    problem = customer_cancellation_problem(status, booking.scheduled_at, _now(), settings.CANCELLATION_CUTOFF_HOURS)
    if problem:
        raise ConflictError(problem, code="cancellation_not_allowed")
    _transition(db, booking, BookingStatus.CANCELLED, user, reason or "Cancelled by customer")
    db.commit()
    logger.info("Booking cancelled id=%s by user=%s", booking.id, user.id)
    return get_booking_or_404(db, booking_id)


def admin_update_status(
    db: Session, admin: User, booking_id: int, target: BookingStatus, note: str | None = None
) -> Booking:
    booking = _lock_booking(db, booking_id)
    previous = booking.status
    _transition(db, booking, target, admin, note)
    db.commit()
    logger.info("Booking id=%s status %s -> %s by admin=%s", booking.id, previous, target.value, admin.id)
    return get_booking_or_404(db, booking_id)


# --------------------------------------------------------------------------- dashboards
def _counts_by_status(rows) -> dict[str, int]:
    counts = {s.value: 0 for s in BookingStatus}
    counts.update({status: n for status, n in rows})
    return counts


def customer_summary(db: Session, user: User) -> BookingSummary:
    by_status = _counts_by_status(
        db.execute(select(Booking.status, func.count()).where(Booking.user_id == user.id).group_by(Booking.status))
    )
    upcoming_rows = db.scalars(
        _base_query()
        .where(
            Booking.user_id == user.id,
            Booking.status.in_([BookingStatus.PENDING.value, BookingStatus.CONFIRMED.value]),
            Booking.scheduled_at >= _now(),
        )
        .order_by(Booking.scheduled_at.asc(), Booking.id.asc())
        .limit(5)
    ).unique()
    return BookingSummary(
        total=sum(by_status.values()), by_status=by_status, upcoming=[to_out(b) for b in upcoming_rows]
    )


def admin_stats(db: Session) -> AdminStats:
    by_status = _counts_by_status(db.execute(select(Booking.status, func.count()).group_by(Booking.status)))

    def revenue(statuses: list[str]) -> Decimal:
        return db.scalar(
            select(func.coalesce(func.sum(Booking.total_price), 0)).where(Booking.status.in_(statuses))
        ) or Decimal(0)

    start_of_day = _now().replace(hour=0, minute=0, second=0, microsecond=0)
    return AdminStats(
        total_bookings=sum(by_status.values()),
        by_status=by_status,
        revenue_completed=Decimal(revenue([BookingStatus.COMPLETED.value])),
        revenue_pipeline=Decimal(revenue(PIPELINE_STATUSES)),
        active_services=db.scalar(select(func.count()).select_from(Service).where(Service.is_active.is_(True))) or 0,
        total_customers=db.scalar(select(func.count()).select_from(User).where(User.role == UserRole.CUSTOMER.value))
        or 0,
        bookings_today=db.scalar(
            select(func.count()).where(
                Booking.scheduled_at >= start_of_day,
                Booking.scheduled_at < start_of_day + timedelta(days=1),
                Booking.status != BookingStatus.CANCELLED.value,
            )
        )
        or 0,
    )
