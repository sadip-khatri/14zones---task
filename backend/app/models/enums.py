from enum import Enum, StrEnum


class UserRole(StrEnum):
    CUSTOMER = "CUSTOMER"
    ADMIN = "ADMIN"


class BookingStatus(StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


def enum_values(enum_cls: type[Enum]) -> str:
    """SQL fragment like `'A', 'B'` used in CHECK constraints."""
    return ", ".join(f"'{e.value}'" for e in enum_cls)
