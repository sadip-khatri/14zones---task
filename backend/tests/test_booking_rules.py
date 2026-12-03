"""Pure unit tests for the booking state machine and cancellation rules."""

from datetime import UTC, datetime, timedelta
from itertools import product

import pytest

from app.domain.booking_rules import (
    ALLOWED_TRANSITIONS,
    can_transition,
    customer_cancellation_problem,
    is_on_slot_boundary,
    next_statuses,
)
from app.models.enums import BookingStatus as S

VALID = {
    (S.PENDING, S.CONFIRMED),
    (S.PENDING, S.CANCELLED),
    (S.CONFIRMED, S.IN_PROGRESS),
    (S.CONFIRMED, S.CANCELLED),
    (S.IN_PROGRESS, S.COMPLETED),
}


@pytest.mark.parametrize(("current", "target"), list(product(S, S)))
def test_transition_matrix_is_exactly_the_documented_one(current, target):
    assert can_transition(current, target) is ((current, target) in VALID)


def test_terminal_states_have_no_exits():
    assert ALLOWED_TRANSITIONS[S.COMPLETED] == frozenset()
    assert ALLOWED_TRANSITIONS[S.CANCELLED] == frozenset()
    assert next_statuses(S.PENDING) == [S.CONFIRMED, S.CANCELLED]


NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


def test_customer_can_cancel_pending_or_confirmed_outside_cutoff():
    later = NOW + timedelta(hours=5)
    assert customer_cancellation_problem(S.PENDING, later, NOW, 2) is None
    assert customer_cancellation_problem(S.CONFIRMED, later, NOW, 2) is None


@pytest.mark.parametrize("status", [S.IN_PROGRESS, S.COMPLETED, S.CANCELLED])
def test_customer_cannot_cancel_other_statuses(status):
    assert customer_cancellation_problem(status, NOW + timedelta(days=1), NOW, 2)


def test_customer_cannot_cancel_inside_cutoff_window():
    assert customer_cancellation_problem(S.PENDING, NOW + timedelta(hours=1, minutes=59), NOW, 2)
    assert customer_cancellation_problem(S.PENDING, NOW + timedelta(hours=2), NOW, 2) is None


def test_slot_boundary():
    assert is_on_slot_boundary(datetime(2026, 1, 1, 10, 45, tzinfo=UTC), 15)
    assert not is_on_slot_boundary(datetime(2026, 1, 1, 10, 40, tzinfo=UTC), 15)
    assert not is_on_slot_boundary(datetime(2026, 1, 1, 10, 45, 30, tzinfo=UTC), 15)
