"""Shared FastAPI dependencies: DB session, authentication and role checks."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User, UserRole

# Registers the "Authorize" button in Swagger UI. auto_error=False so *we* produce the 401 body.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/token", auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def _user_from_token(db: Session, token: str) -> User:
    payload = decode_access_token(token)
    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError):
        raise UnauthorizedError("Could not validate credentials", code="invalid_token") from None
    user = db.get(User, user_id)
    # Role and active flag come from the DB, not the token, so demotions/deactivations apply immediately.
    if user is None or not user.is_active:
        raise UnauthorizedError("Could not validate credentials", code="invalid_token")
    return user


def get_current_user(db: DbSession, token: Annotated[str | None, Depends(oauth2_scheme)]) -> User:
    if not token:
        raise UnauthorizedError("Not authenticated", code="not_authenticated")
    return _user_from_token(db, token)


def get_optional_user(db: DbSession, token: Annotated[str | None, Depends(oauth2_scheme)]) -> User | None:
    """For public endpoints that behave differently for signed-in users. A *bad* token is still a 401."""
    return _user_from_token(db, token) if token else None


def require_roles(*roles: UserRole) -> Callable[[User], User]:
    allowed = {r.value for r in roles}

    def checker(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in allowed:
            raise ForbiddenError("You do not have permission to perform this action", code="insufficient_role")
        return user

    return checker


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]
CustomerUser = Annotated[User, Depends(require_roles(UserRole.CUSTOMER))]
