"""Test fixtures.

By default tests run on a throw-away SQLite file (fast, zero setup). To run them against PostgreSQL:

    TEST_DATABASE_URL=postgresql+psycopg://booking:booking@localhost:5432/booking_test pytest
"""

import os
from datetime import UTC, datetime, timedelta

# Must be set before the app (and its engine) is imported.
TEST_DB_URL = os.environ.get("TEST_DATABASE_URL", "sqlite:///./test_booking.db")
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["ENVIRONMENT"] = "test"
os.environ["LOG_LEVEL"] = "WARNING"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event  # noqa: E402

from app.core.security import create_access_token, hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Service, User, UserRole  # noqa: E402

if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _):  # noqa: ANN001
        dbapi_conn.execute("PRAGMA foreign_keys=ON")


@pytest.fixture(scope="session", autouse=True)
def _schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)
    engine.dispose()
    if engine.dialect.name == "sqlite":
        try:
            os.remove("test_booking.db")
        except FileNotFoundError:
            pass


@pytest.fixture(autouse=True)
def _clean_tables():
    yield
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def make_user(db, email, role=UserRole.CUSTOMER, name="Test User", password="Passw0rd!", active=True) -> User:
    user = User(
        email=email,
        full_name=name,
        hashed_password=hash_password(password),
        role=role.value,
        is_active=active,
        phone="+977 9800000000",
    )
    db.add(user)
    db.commit()
    return user


def auth_header(user: User, **kwargs) -> dict[str, str]:
    token, _ = create_access_token(user.id, user.role, **kwargs)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin(db):
    return make_user(db, "admin@test.com", UserRole.ADMIN, "Admin")


@pytest.fixture
def customer(db):
    return make_user(db, "alice@test.com", name="Alice")


@pytest.fixture
def customer2(db):
    return make_user(db, "bob@test.com", name="Bob")


@pytest.fixture
def admin_h(admin):
    return auth_header(admin)


@pytest.fixture
def alice_h(customer):
    return auth_header(customer)


@pytest.fixture
def bob_h(customer2):
    return auth_header(customer2)


@pytest.fixture
def make_service(db):
    def _make(**overrides) -> Service:
        data = dict(
            name="Deep Cleaning",
            description="Thorough clean",
            category="Cleaning",
            price=100,
            duration_minutes=120,
            max_bookings_per_slot=1,
            is_active=True,
            is_available=True,
        )
        data.update(overrides)
        service = Service(**data)
        db.add(service)
        db.commit()
        return service

    return _make


@pytest.fixture
def service(make_service):
    return make_service()


def slot(*, days: int = 3, hour: int = 10, minute: int = 0) -> datetime:
    """A valid future slot (UTC, on a 15-minute boundary)."""
    base = datetime.now(UTC) + timedelta(days=days)
    return base.replace(hour=hour, minute=minute, second=0, microsecond=0)


def soon(minutes: int) -> datetime:
    """The first 15-minute boundary at least `minutes` from now."""
    t = datetime.now(UTC) + timedelta(minutes=minutes)
    t = t.replace(second=0, microsecond=0)
    return t + timedelta(minutes=(-t.minute) % 15)


def booking_payload(service_id: int, when: datetime | None = None, **overrides) -> dict:
    payload = {
        "service_id": service_id,
        "scheduled_at": (when or slot()).isoformat(),
        "contact_phone": "+977 9812345678",
        "address": "Kathmandu",
        "notes": "Please call before arriving",
    }
    payload.update(overrides)
    return payload
