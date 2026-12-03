"""Pure booking business rules (no I/O) so they are trivial to unit test.

State machine
-------------
    PENDING ──► CONFIRMED ──► IN_PROGRESS ──► COMPLETED
       │            │
       └────────────┴──────► CANCELLED

COMPLETED and CANCELLED are terminal. Reopening a finished booking is deliberately *not*
supported: the customer simply makes a new booking, which keeps the audit trail honest.
"""

from datetime import datetime, timedelta

from app.models.enums import BookingStatus

S = BookingStatus

ALLOWED_TRANSITIONS: dict[BookingStatus, frozenset[BookingStatus]] = {
    S.PENDING: frozenset({S.CONFIRMED, S.CANCELLED}),
    S.CONFIRMED: frozenset({S.IN_PROGRESS, S.CANCELLED}),
    S.IN_PROGRESS: frozenset({S.COMPLETED}),
    S.COMPLETED: frozenset(),
    S.CANCELLED: frozenset(),
}

# What a *customer* may cancel themselves (admins can cancel anything the state machine allows).
CUSTOMER_CANCELLABLE: frozenset[BookingStatus] = frozenset({S.PENDING, S.CONFIRMED})


def can_transition(current: BookingStatus, target: BookingStatus) -> bool:
    return target in ALLOWED_TRANSITIONS[current]


def next_statuses(current: BookingStatus) -> list[BookingStatus]:
    return [s for s in BookingStatus if s in ALLOWED_TRANSITIONS[current]]


def customer_cancellation_problem(
    status: BookingStatus, scheduled_at: datetime, now: datetime, cutoff_hours: int
) -> str | None:
    """Return a human readable reason the customer can't cancel, or None if they can."""
    if status not in CUSTOMER_CANCELLABLE:
        return f"A {status.value} booking can no longer be cancelled"
    if scheduled_at - now < timedelta(hours=cutoff_hours):
        return f"Bookings can only be cancelled at least {cutoff_hours} hour(s) before they start"
    return None


def is_on_slot_boundary(value: datetime, slot_minutes: int) -> bool:
    return value.second == 0 and value.microsecond == 0 and value.minute % slot_minutes == 0
