"""Small query helpers shared by the use cases."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import Select, asc, desc, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.core.exceptions import BusinessRuleError
from app.schemas.common import PaginationParams


def escape_like(value: str) -> str:
    """Escape LIKE wildcards so user input is matched literally."""
    return value.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")


def ilike_contains(column: InstrumentedAttribute, term: str):
    return column.ilike(f"%{escape_like(term.strip())}%", escape="\\")


def order_clause(sort_map: dict[str, InstrumentedAttribute], sort_by: str, order: str, tiebreak: InstrumentedAttribute):
    column = sort_map[sort_by]
    direction = asc if order == "asc" else desc
    # Secondary sort on the PK keeps pagination stable when many rows share a sort value.
    return [direction(column), direction(tiebreak)]


def paginate(db: Session, stmt: Select, params: PaginationParams) -> tuple[list[Any], int]:
    """Run `stmt` twice-in-one: total count (without ORDER BY) and the requested page."""
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = list(db.scalars(stmt.limit(params.page_size).offset(params.offset)).unique())
    return rows, total


def _parse(value: str, field: str) -> tuple[datetime, bool]:
    """Parse `YYYY-MM-DD` or an ISO-8601 datetime. Returns (value_in_utc, was_date_only)."""
    value = value.strip()
    try:
        if len(value) == 10:
            return datetime.combine(date.fromisoformat(value), time.min, tzinfo=UTC), True
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise BusinessRuleError(
            f"{field} must be a date (YYYY-MM-DD) or an ISO-8601 datetime", code="invalid_date"
        ) from None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC), False


def date_range_criteria(column: InstrumentedAttribute, date_from: str | None, date_to: str | None) -> list:
    """Inclusive range filter. A bare date in `date_to` covers that entire (UTC) day."""
    criteria = []
    start = end = None
    if date_from:
        start, _ = _parse(date_from, "date_from")
        criteria.append(column >= start)
    if date_to:
        end, date_only = _parse(date_to, "date_to")
        criteria.append(column < end + timedelta(days=1) if date_only else column <= end)
    if start and end and start > end:
        raise BusinessRuleError("date_from must not be after date_to", code="invalid_date_range")
    return criteria
