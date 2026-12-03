from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import AdminUser, DbSession
from app.models import UserRole
from app.schemas.common import Page, Pagination, SortOrder
from app.schemas.user import UserOut
from app.usecases import users as user_usecase
from app.usecases.users import UserSortField

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=Page[UserOut], summary="List users (admin)")
def list_users(
    db: DbSession,
    _: AdminUser,
    params: Pagination,
    q: Annotated[str | None, Query(description="Search name or email", max_length=100)] = None,
    role: UserRole | None = None,
    is_active: bool | None = None,
    sort_by: UserSortField = "created_at",
    order: SortOrder = "desc",
):
    return user_usecase.list_users(db, params, q=q, role=role, is_active=is_active, sort_by=sort_by, order=order)
