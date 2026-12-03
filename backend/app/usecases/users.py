from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, UserRole
from app.schemas.common import Page, PaginationParams, SortOrder
from app.schemas.user import UserOut
from app.usecases._helpers import ilike_contains, order_clause, paginate

UserSortField = Literal["created_at", "full_name", "email"]

SORT_MAP = {"created_at": User.created_at, "full_name": User.full_name, "email": User.email}


def list_users(
    db: Session,
    params: PaginationParams,
    *,
    q: str | None = None,
    role: UserRole | None = None,
    is_active: bool | None = None,
    sort_by: UserSortField = "created_at",
    order: SortOrder = "desc",
) -> Page[UserOut]:
    stmt = select(User)
    if q and q.strip():
        stmt = stmt.where(ilike_contains(User.full_name, q) | ilike_contains(User.email, q))
    if role:
        stmt = stmt.where(User.role == role.value)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    stmt = stmt.order_by(*order_clause(SORT_MAP, sort_by, order, User.id))
    rows, total = paginate(db, stmt, params)
    return Page.build([UserOut.model_validate(u) for u in rows], total, params)
