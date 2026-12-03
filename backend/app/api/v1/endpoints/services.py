from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import AdminUser, DbSession, OptionalUser
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.models import UserRole
from app.schemas.common import Page, Pagination, SortOrder
from app.schemas.service import ServiceCreate, ServiceOut, ServiceSortField, ServiceUpdate
from app.usecases import catalog

router = APIRouter(prefix="/services", tags=["Services"])


@router.get("", response_model=Page[ServiceOut], summary="Browse / search services (public)")
def list_services(
    db: DbSession,
    user: OptionalUser,
    params: Pagination,
    q: Annotated[str | None, Query(description="Search in name and description", max_length=100)] = None,
    category: Annotated[str | None, Query(max_length=60)] = None,
    min_price: Annotated[Decimal | None, Query(ge=0)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0)] = None,
    available_only: Annotated[bool, Query(description="Hide services that are temporarily unavailable")] = False,
    include_inactive: Annotated[bool, Query(description="Admin only: include deactivated services")] = False,
    sort_by: ServiceSortField = "created_at",
    order: SortOrder = "desc",
):
    if include_inactive:
        if user is None:
            raise UnauthorizedError("Not authenticated", code="not_authenticated")
        if user.role != UserRole.ADMIN.value:
            raise ForbiddenError("Only admins can list inactive services", code="insufficient_role")
    return catalog.list_services(
        db,
        params,
        q=q,
        category=category,
        min_price=min_price,
        max_price=max_price,
        available_only=available_only,
        include_inactive=include_inactive,
        sort_by=sort_by,
        order=order,
    )


# NOTE: declared before "/{service_id}" so "categories" is not parsed as an id.
@router.get("/categories", response_model=list[str], summary="List categories of active services")
def list_categories(db: DbSession):
    return catalog.list_categories(db)


@router.get("/{service_id}", response_model=ServiceOut, summary="Get one service (public)")
def get_service(service_id: int, db: DbSession, user: OptionalUser):
    is_admin = user is not None and user.role == UserRole.ADMIN.value
    return catalog.get_service_or_404(db, service_id, include_inactive=is_admin)


@router.post("", response_model=ServiceOut, status_code=status.HTTP_201_CREATED, summary="Create a service (admin)")
def create_service(data: ServiceCreate, db: DbSession, _: AdminUser):
    return catalog.create_service(db, data)


@router.put("/{service_id}", response_model=ServiceOut, summary="Replace a service's details (admin)")
def replace_service(service_id: int, data: ServiceCreate, db: DbSession, _: AdminUser):
    return catalog.update_service(db, service_id, ServiceUpdate(**data.model_dump()))


@router.patch("/{service_id}", response_model=ServiceOut, summary="Partially update a service (admin)")
def update_service(service_id: int, data: ServiceUpdate, db: DbSession, _: AdminUser):
    return catalog.update_service(db, service_id, data)


@router.delete(
    "/{service_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate a service (admin)",
    description="Soft delete: the service disappears for customers but existing bookings keep their history.",
)
def delete_service(service_id: int, db: DbSession, _: AdminUser):
    catalog.deactivate_service(db, service_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
