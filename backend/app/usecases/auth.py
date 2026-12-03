import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User, UserRole
from app.schemas.auth import TokenResponse
from app.schemas.user import UserCreate, UserOut

logger = logging.getLogger(__name__)

# Verified against when the email is unknown so response time doesn't reveal which emails exist.
_DUMMY_HASH = hash_password("not-a-real-password-1")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == normalize_email(email)))


def register_customer(db: Session, data: UserCreate) -> User:
    """Public sign-up. The role is never taken from the client: self-registered users are customers."""
    if get_user_by_email(db, data.email):
        raise ConflictError("An account with this email already exists", code="email_taken")
    user = User(
        email=normalize_email(data.email),
        full_name=data.full_name,
        phone=data.phone,
        hashed_password=hash_password(data.password),
        role=UserRole.CUSTOMER.value,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # two simultaneous sign-ups with the same email
        db.rollback()
        raise ConflictError("An account with this email already exists", code="email_taken") from None
    logger.info("User registered id=%s", user.id)
    return user


def authenticate(db: Session, email: str, password: str) -> TokenResponse:
    user = get_user_by_email(db, email)
    if user is None:
        verify_password(password, _DUMMY_HASH)
        raise UnauthorizedError("Incorrect email or password", code="invalid_credentials")
    if not verify_password(password, user.hashed_password):
        logger.warning("Failed login for user id=%s", user.id)
        raise UnauthorizedError("Incorrect email or password", code="invalid_credentials")
    if not user.is_active:
        raise ForbiddenError("This account has been deactivated", code="account_disabled")
    token, expires_in = create_access_token(user.id, user.role)
    logger.info("User logged in id=%s role=%s", user.id, user.role)
    return TokenResponse(access_token=token, expires_in=expires_in, user=UserOut.model_validate(user))
