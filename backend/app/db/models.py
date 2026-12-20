"""Database schema (SQLAlchemy 2.0). Replaces _legacy/database/create.sql.

Changes vs legacy:
- `meal_types` (which actually held Food-101 dish names) -> `food_classes` (one taxonomy with nutrition + density,
  seeded from ml/src/foodest/nutrition/food_classes.csv); real meal type is an enum on `meals`;
- every photo analysis is stored (`analyses`: pipeline version, parameters, full JSON result) -> reproducible;
- `meal_items` keep both the predicted and the (possibly user-corrected) values -> future training data.
"""
from __future__ import annotations

import enum
import secrets
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .session import Base


def new_public_id() -> str:
    """Opaque id shown in URLs / API instead of the sequential integer key (72 random bits, 12 url-safe chars)."""
    return secrets.token_urlsafe(9)


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Gender(str, enum.Enum):
    male = "male"
    female = "female"


class MealType(str, enum.Enum):
    breakfast = "breakfast"
    lunch = "lunch"
    dinner = "dinner"
    snack = "snack"


class AnalysisStatus(str, enum.Enum):
    done = "done"
    failed = "failed"


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100), default="")
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verify_token: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    verify_token_expires: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    profile: Mapped["Profile"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class Profile(Base):
    __tablename__ = "profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    gender: Mapped[Gender | None] = mapped_column(Enum(Gender), nullable=True)
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    height_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    target_weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    daily_kcal_goal: Mapped[float | None] = mapped_column(Float, nullable=True)
    default_plate_cm: Mapped[float | None] = mapped_column(Float, nullable=True)   # used when a photo has none
    avatar_path: Mapped[str | None] = mapped_column(String(255), nullable=True)

    user: Mapped[User] = relationship(back_populates="profile")


class FoodClass(Base):
    __tablename__ = "food_classes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    label: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name_uk: Mapped[str] = mapped_column(String(120))
    kcal_100g: Mapped[float] = mapped_column(Float)
    protein_g: Mapped[float] = mapped_column(Float)
    fat_g: Mapped[float] = mapped_column(Float)
    carbs_g: Mapped[float] = mapped_column(Float)
    density_g_ml: Mapped[float] = mapped_column(Float)
    group: Mapped[str] = mapped_column(String(40), default="")
    source: Mapped[str] = mapped_column(String(80), default="")


class Analysis(Base):
    __tablename__ = "analyses"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    image_path: Mapped[str] = mapped_column(String(255))
    plate_diameter_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[AnalysisStatus] = mapped_column(Enum(AnalysisStatus))
    pipeline_version: Mapped[str] = mapped_column(String(255), default="")
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Meal(Base):
    __tablename__ = "meals"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)                 # internal key (FKs, joins)
    public_id: Mapped[str] = mapped_column(String(16), unique=True, index=True, default=new_public_id)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    analysis_id: Mapped[str | None] = mapped_column(ForeignKey("analyses.id", ondelete="SET NULL"), nullable=True)
    meal_type: Mapped[MealType] = mapped_column(Enum(MealType), default=MealType.snack)
    eaten_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    items: Mapped[list["MealItem"]] = relationship(back_populates="meal", cascade="all, delete-orphan",
                                                   order_by="MealItem.id")


class MealItem(Base):
    __tablename__ = "meal_items"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    public_id: Mapped[str] = mapped_column(String(16), unique=True, index=True, default=new_public_id)
    meal_id: Mapped[int] = mapped_column(ForeignKey("meals.id", ondelete="CASCADE"), index=True)
    food_class_id: Mapped[int | None] = mapped_column(ForeignKey("food_classes.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(120))
    mass_g: Mapped[float] = mapped_column(Float)
    kcal: Mapped[float] = mapped_column(Float)
    protein_g: Mapped[float] = mapped_column(Float, default=0)
    fat_g: Mapped[float] = mapped_column(Float, default=0)
    carbs_g: Mapped[float] = mapped_column(Float, default=0)
    # what the pipeline predicted (kept for evaluation / future training)
    predicted_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    predicted_mass_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_corrected: Mapped[bool] = mapped_column(Boolean, default=False)

    meal: Mapped[Meal] = relationship(back_populates="items")
    food_class: Mapped[FoodClass | None] = relationship()
