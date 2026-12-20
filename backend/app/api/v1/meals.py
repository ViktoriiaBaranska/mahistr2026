"""Food diary: meals with items (from an analysis or entered manually) + daily statistics.

Time convention: `eaten_at` is the user's LOCAL wall-clock time (naive). Aware datetimes from clients are
converted to local time; "today" / periods are local dates. (`created_at` columns are UTC.)
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ...db.models import Analysis, FoodClass, Meal, MealItem
from ...schemas import DayStats, MealIn, MealItemOut, MealItemUpdate, MealOut
from ...services.food_classes import nutrients
from ..deps import DB, CurrentUser

router = APIRouter(tags=["meals"])
NUTR = ("kcal", "protein_g", "fat_g", "carbs_g")


def meal_out(m: Meal) -> MealOut:
    totals = {k: round(sum(getattr(i, k) for i in m.items), 2) for k in (*NUTR, "mass_g")}
    return MealOut(id=m.public_id, meal_type=m.meal_type, eaten_at=m.eaten_at, note=m.note, analysis_id=m.analysis_id,
                   items=[MealItemOut.model_validate(i) for i in m.items], totals=totals,
                   image_url=f"/api/v1/analysis/{m.analysis_id}/files/image" if m.analysis_id else None)


def _fill_item(item: MealItem, fc: FoodClass | None, mass_g: float, manual: dict | None = None) -> None:
    item.mass_g = mass_g
    if fc is not None:
        item.food_class_id, item.name = fc.id, fc.name_uk
        for k, v in nutrients(fc, mass_g).items():
            setattr(item, k, round(v, 2))
    elif manual is not None:
        for k in NUTR:
            if manual.get(k) is None:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                                    f"'{k}' is required when food_class_id is not given")
            setattr(item, k, manual[k])


def _get_class(db, fc_id: int | None) -> FoodClass | None:
    if fc_id is None:
        return None
    fc = db.get(FoodClass, fc_id)
    if fc is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"food_class_id {fc_id} not found")
    return fc


@router.post("/meals", response_model=MealOut, status_code=status.HTTP_201_CREATED)
def create_meal(data: MealIn, user: CurrentUser, db: DB):
    if data.analysis_id:
        a = db.get(Analysis, data.analysis_id)
        if a is None or a.user_id != user.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Аналіз не знайдено")
    meal = Meal(user_id=user.id, meal_type=data.meal_type, eaten_at=local_naive(data.eaten_at), note=data.note,
                analysis_id=data.analysis_id)
    for it in data.items:
        fc = _get_class(db, it.food_class_id)
        item = MealItem(name=it.name or (fc.name_uk if fc else "страва"), predicted_label=it.predicted_label,
                        predicted_mass_g=it.predicted_mass_g)
        _fill_item(item, fc, it.mass_g, it.model_dump())
        if it.predicted_mass_g is not None:
            item.is_corrected = abs(it.predicted_mass_g - it.mass_g) > 0.5 or (
                fc is not None and it.predicted_label not in (None, fc.label))
        meal.items.append(item)
    db.add(meal)
    db.commit()
    db.refresh(meal)
    return meal_out(meal)


def local_naive(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now()
    return dt.astimezone().replace(tzinfo=None) if dt.tzinfo else dt


def _period(date_from: date | None, date_to: date | None) -> tuple[datetime, datetime]:
    today = date.today()
    d_to = date_to or today
    d_from = date_from or d_to
    return datetime.combine(d_from, time.min), datetime.combine(d_to + timedelta(days=1), time.min)


@router.get("/meals", response_model=list[MealOut])
def list_meals(user: CurrentUser, db: DB, date_from: date | None = None, date_to: date | None = None):
    """Meals in [date_from, date_to] (inclusive, default: today)."""
    a, b = _period(date_from, date_to)
    rows = db.scalars(select(Meal).options(selectinload(Meal.items))
                      .where(Meal.user_id == user.id, Meal.eaten_at >= a, Meal.eaten_at < b)
                      .order_by(Meal.eaten_at.desc())).all()
    return [meal_out(m) for m in rows]


def _own(db, user, meal_id: str) -> Meal:
    m = db.scalar(select(Meal).where(Meal.public_id == meal_id))
    if m is None or m.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Запис не знайдено")
    return m


@router.get("/meals/{meal_id}", response_model=MealOut)
def get_meal(meal_id: str, user: CurrentUser, db: DB):
    return meal_out(_own(db, user, meal_id))


@router.patch("/meals/{meal_id}/items/{item_id}", response_model=MealOut)
def update_item(meal_id: str, item_id: str, data: MealItemUpdate, user: CurrentUser, db: DB):
    """Correct class and/or mass of an item; nutrients are recomputed; the item is marked as corrected."""
    m = _own(db, user, meal_id)
    item = next((i for i in m.items if i.public_id == item_id), None)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Позицію не знайдено")
    fc = _get_class(db, data.food_class_id) if data.food_class_id is not None else item.food_class
    mass = data.mass_g if data.mass_g is not None else item.mass_g
    if fc is not None:
        _fill_item(item, fc, mass)
    else:
        k = mass / item.mass_g
        for n in NUTR:
            setattr(item, n, round(getattr(item, n) * k, 2))
        item.mass_g = mass
    item.is_corrected = True
    db.commit()
    db.refresh(m)
    return meal_out(m)


@router.delete("/meals/{meal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_meal(meal_id: str, user: CurrentUser, db: DB):
    db.delete(_own(db, user, meal_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/stats/daily", response_model=list[DayStats])
def daily_stats(user: CurrentUser, db: DB, date_from: date | None = None, date_to: date | None = None):
    """Per-day totals in [date_from, date_to] (default: last 7 days), days without meals included as zeros."""
    date_to = date_to or date.today()
    date_from = date_from or (date_to - timedelta(days=6))
    a, b = _period(date_from, date_to)
    meals = db.scalars(select(Meal).options(selectinload(Meal.items))
                       .where(Meal.user_id == user.id, Meal.eaten_at >= a, Meal.eaten_at < b)).all()
    acc = defaultdict(lambda: dict(kcal=0.0, protein_g=0.0, fat_g=0.0, carbs_g=0.0, mass_g=0.0, meals=0))
    for m in meals:
        d = acc[m.eaten_at.date()]
        d["meals"] += 1
        for i in m.items:
            for k in (*NUTR, "mass_g"):
                d[k] += getattr(i, k)
    out, d = [], date_from
    while d <= date_to:
        v = acc.get(d, dict(kcal=0, protein_g=0, fat_g=0, carbs_g=0, mass_g=0, meals=0))
        out.append(DayStats(date=d, **{k: round(x, 1) if isinstance(x, float) else x for k, x in v.items()}))
        d += timedelta(days=1)
    return out
