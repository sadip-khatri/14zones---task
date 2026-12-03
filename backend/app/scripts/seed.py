"""Idempotent seed: creates the admin account and (optionally) demo data.

    python -m app.scripts.seed

Admin credentials come from ADMIN_EMAIL / ADMIN_PASSWORD. Demo customers, services and bookings
are only created when SEED_DEMO_DATA=true. Safe to run on every container start.
"""

import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import setup_logging
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Booking, BookingStatus, BookingStatusHistory, Service, User, UserRole

logger = logging.getLogger("seed")

DEMO_CUSTOMERS = [
    ("customer@example.com", "Demo Customer", "Customer@123", "+977 9800000001"),
    ("sita@example.com", "Sita Sharma", "Customer@123", "+977 9800000002"),
]

DEMO_SERVICES = [
    (
        "Home Deep Cleaning",
        "Full deep clean of rooms, kitchen and bathrooms by a trained two-person crew.",
        "Cleaning",
        "120.00",
        180,
        2,
    ),
    (
        "Standard Cleaning",
        "Regular dusting, mopping and surface cleaning for apartments up to 2 bedrooms.",
        "Cleaning",
        "60.00",
        90,
        3,
    ),
    (
        "Plumbing Repair",
        "Leak fixes, tap and pipe replacement, drain unblocking. Parts billed separately.",
        "Repairs",
        "45.00",
        60,
        1,
    ),
    (
        "Electrical Inspection",
        "Safety inspection of wiring, sockets and the distribution board with a written report.",
        "Repairs",
        "70.00",
        90,
        1,
    ),
    (
        "AC Servicing",
        "Filter wash, gas pressure check and coil cleaning for split and window units.",
        "Appliances",
        "35.00",
        60,
        2,
    ),
    ("Haircut & Styling", "Wash, cut and style with a senior stylist.", "Beauty", "25.00", 45, 3),
    ("Massage Therapy (60 min)", "Relaxing full-body massage in a private room.", "Wellness", "55.00", 60, 2),
    ("Garden Maintenance", "Lawn mowing, hedge trimming and seasonal planting.", "Outdoor", "50.00", 120, 1),
]


def get_or_create_user(
    db: Session, email: str, name: str, password: str, role: UserRole, phone: str | None = None
) -> User:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user:
        return user
    user = User(
        email=email.lower(), full_name=name, hashed_password=hash_password(password), role=role.value, phone=phone
    )
    db.add(user)
    db.flush()
    logger.info("Created %s %s", role.value.lower(), email)
    return user


def seed_demo(db: Session) -> None:
    customers = [get_or_create_user(db, e, n, p, UserRole.CUSTOMER, ph) for e, n, p, ph in DEMO_CUSTOMERS]

    if db.scalar(select(Service.id).limit(1)) is not None:
        logger.info("Services already exist; skipping demo catalogue")
        return
    services = [
        Service(name=n, description=d, category=c, price=Decimal(p), duration_minutes=dur, max_bookings_per_slot=cap)
        for n, d, c, p, dur, cap in DEMO_SERVICES
    ]
    db.add_all(services)
    db.flush()

    # A spread of bookings in different states so dashboards/filters have something to show.
    base = (datetime.now(UTC) + timedelta(days=2)).replace(hour=4, minute=15, second=0, microsecond=0)
    plan = [
        (customers[0], services[0], 0, BookingStatus.PENDING),
        (customers[0], services[2], 1, BookingStatus.CONFIRMED),
        (customers[0], services[5], -5, BookingStatus.COMPLETED),
        (customers[1], services[4], 2, BookingStatus.PENDING),
        (customers[1], services[6], -3, BookingStatus.CANCELLED),
        (customers[1], services[1], 3, BookingStatus.IN_PROGRESS),
    ]
    for user, service, day_offset, status in plan:
        booking = Booking(
            user_id=user.id,
            service_id=service.id,
            scheduled_at=base + timedelta(days=day_offset),
            status=status.value,
            contact_phone=user.phone or "+977 9800000000",
            address="Lalitpur, Nepal",
            notes="Seeded demo booking",
            total_price=service.price,
        )
        db.add(booking)
        db.flush()
        db.add(
            BookingStatusHistory(
                booking_id=booking.id, from_status=None, to_status=BookingStatus.PENDING.value, changed_by_id=user.id
            )
        )
        if status is not BookingStatus.PENDING:
            db.add(
                BookingStatusHistory(
                    booking_id=booking.id,
                    from_status=BookingStatus.PENDING.value,
                    to_status=status.value,
                    changed_by_id=user.id,
                )
            )
    logger.info("Seeded %d services and %d bookings", len(services), len(plan))


def main() -> None:
    setup_logging()
    with SessionLocal() as db:
        get_or_create_user(db, settings.ADMIN_EMAIL, settings.ADMIN_NAME, settings.ADMIN_PASSWORD, UserRole.ADMIN)
        if settings.SEED_DEMO_DATA:
            seed_demo(db)
        db.commit()
    logger.info("Seeding complete")


if __name__ == "__main__":
    main()
