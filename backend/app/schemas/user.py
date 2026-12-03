import re
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator

from app.models.enums import UserRole
from app.schemas.common import ORMModel

PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-()]{6,24}$")

FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]


def validate_phone(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    if not PHONE_RE.match(value):
        raise ValueError("Enter a valid phone number (digits, spaces, +, -, parentheses)")
    return value


class UserCreate(BaseModel):
    email: EmailStr
    full_name: FullName
    # bcrypt ignores everything past 72 bytes, so cap the length instead of silently truncating.
    password: str = Field(min_length=8, max_length=72)
    phone: str | None = None

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not (any(c.isalpha() for c in v) and any(c.isdigit() for c in v)):
            raise ValueError("Password must contain at least one letter and one number")
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password is too long (max 72 bytes)")
        return v

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        return validate_phone(v)


class UserOut(ORMModel):
    id: int
    email: EmailStr
    full_name: str
    phone: str | None
    role: UserRole
    is_active: bool
    created_at: datetime


class UserBrief(ORMModel):
    id: int
    email: EmailStr
    full_name: str
