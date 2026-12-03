"""Service catalogue: browsing for everyone, management for admins."""

import logging
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleError, NotFoundError
from app.models import Service
from app.schemas.common import Page, PaginationParams, SortOrder
from app.schemas.service import ServiceCreate, ServiceOut, ServiceSortField, ServiceUpdate
from app.usecases._helpers import ilike_contains, order_clause, paginate

logger = logging.getLogger(__name__)

SORT_MAP = {
    "created_at": Service.created_at,
    "name": Service.name,
    "price": Service.price,
    "duration_minutes": Service.duration_minutes,
}


def list_services(
    db: Session,
    params: PaginationParams,
    *,
    q: str | None = None,
    category: str | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    available_only: bool = False,
    include_inactive: bool = False,
    sort_by: ServiceSortField = "created_at",
    order: SortOrder = "desc",
) -> Page[ServiceOut]:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise BusinessRuleError("min_price must not be greater than max_price", code="invalid_price_range")

    stmt = select(Service)
    if not include_inactive:
        stmt = stmt.where(Service.is_active.is_(True))
    if available_only:
        stmt = stmt.where(Service.is_available.is_(True))
    if q and q.strip():
        term = q.strip()
        stmt = stmt.where(ilike_contains(Service.name, term) | ilike_contains(Service.description, term))
    if category:
        stmt = stmt.where(Service.category.ilike(category.strip()))
    if min_price is not None:
        stmt = stmt.where(Service.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Service.price <= max_price)
    stmt = stmt.order_by(*order_clause(SORT_MAP, sort_by, order, Service.id))

    rows, total = paginate(db, stmt, params)
    return Page.build([ServiceOut.model_validate(r) for r in rows], total, params)


def list_categories(db: Session) -> list[str]:
    stmt = select(Service.category).where(Service.is_active.is_(True)).distinct().order_by(Service.category)
    return list(db.scalars(stmt))


def get_service_or_404(db: Session, service_id: int, *, include_inactive: bool = False) -> Service:
    service = db.get(Service, service_id)
    if service is None or (not service.is_active and not include_inactive):
        raise NotFoundError("Service not found", code="service_not_found")
    return service


def create_service(db: Session, data: ServiceCreate) -> Service:
    service = Service(**data.model_dump())
    db.add(service)
    db.commit()
    logger.info("Service created id=%s name=%r", service.id, service.name)
    return service


def update_service(db: Session, service_id: int, data: ServiceUpdate) -> Service:
    service = get_service_or_404(db, service_id, include_inactive=True)
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(service, field, value)
    db.commit()
    logger.info("Service updated id=%s fields=%s", service.id, sorted(changes))
    return service


def deactivate_service(db: Session, service_id: int) -> None:
    """DELETE is a soft delete so booking history keeps pointing at a real row. Idempotent."""
    service = get_service_or_404(db, service_id, include_inactive=True)
    if service.is_active:
        service.is_active = False
        db.commit()
        logger.info("Service deactivated id=%s", service.id)
