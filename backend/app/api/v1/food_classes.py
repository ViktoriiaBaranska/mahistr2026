from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import or_, select

from ...db.models import FoodClass
from ...schemas import FoodClassOut
from ..deps import DB, CurrentUser

router = APIRouter(prefix="/food-classes", tags=["food classes"])


@router.get("", response_model=list[FoodClassOut])
def list_food_classes(db: DB, _: CurrentUser, q: str | None = None, limit: int = 50):
    """Search classes by English label or Ukrainian name (for manual correction in the UI)."""
    stmt = select(FoodClass).order_by(FoodClass.name_uk)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(FoodClass.label.ilike(like), FoodClass.name_uk.ilike(like)))
    return db.scalars(stmt.limit(min(limit, 500))).all()
