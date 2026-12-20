"""Pydantic request/response schemas (API contract, also visible in /docs)."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from .db.models import Gender, MealType


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- auth -------------------------------------------------------------------------------------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(default="", max_length=100)
    gender: Gender | None = None
    height_cm: float | None = Field(default=None, gt=50, lt=260)
    weight_kg: float | None = Field(default=None, gt=20, lt=400)
    target_weight_kg: float | None = Field(default=None, gt=20, lt=400)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class Message(BaseModel):
    message: str


# ---- profile ----------------------------------------------------------------------------------
class ProfileOut(ORM):
    gender: Gender | None = None
    birth_date: date | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    target_weight_kg: float | None = None
    daily_kcal_goal: float | None = None
    default_plate_cm: float | None = None
    has_avatar: bool = False


class UserOut(ORM):
    id: int
    email: EmailStr
    first_name: str
    last_name: str
    is_verified: bool
    created_at: datetime
    profile: ProfileOut | None = None


class ProfileUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    gender: Gender | None = None
    birth_date: date | None = None
    height_cm: float | None = Field(default=None, gt=50, lt=260)
    weight_kg: float | None = Field(default=None, gt=20, lt=400)
    target_weight_kg: float | None = Field(default=None, gt=20, lt=400)
    daily_kcal_goal: float | None = Field(default=None, gt=500, lt=10000)
    default_plate_cm: float | None = Field(default=None, gt=5, lt=50)


# ---- food classes -----------------------------------------------------------------------------
class FoodClassOut(ORM):
    id: int
    label: str
    name_uk: str
    kcal_100g: float
    protein_g: float
    fat_g: float
    carbs_g: float
    density_g_ml: float
    group: str


# ---- analysis ---------------------------------------------------------------------------------
class AnalysisItem(BaseModel):
    label: str
    name_uk: str | None = None
    food_class_id: int | None = None
    label_conf: float
    top_k: list[dict]
    bbox: list[int]
    volume_ml: float
    density_g_ml: float
    mass_g: float
    kcal: float
    protein_g: float
    fat_g: float
    carbs_g: float
    max_height_cm: float
    volume_method: str
    # relief guard (R-012); defaults keep older stored analyses valid
    area_cm2: float | None = None
    mean_height_cm: float | None = None
    volume_source: str = "relief"        # relief | prior (flat relief -> volume from typical thickness, approximate)


class AnalysisOut(BaseModel):
    id: str
    status: str
    created_at: datetime
    plate_diameter_cm: float | None
    pipeline_version: str
    duration_ms: float | None
    items: list[AnalysisItem] = []
    totals: dict = {}
    scale: dict = {}
    warnings: list[str] = []
    image_url: str
    overlay_url: str | None = None
    depth_url: str | None = None
    cloud_url: str | None = None     # binary "FCLD" point cloud for the 3D viewer (see ml/src/foodest/export.py)
    error: str | None = None


# ---- meals ------------------------------------------------------------------------------------
class MealItemIn(BaseModel):
    food_class_id: int | None = None
    name: str | None = Field(default=None, max_length=120)
    mass_g: float = Field(gt=0, lt=5000)
    # nutrients are recomputed from food_class when given; otherwise these are required
    kcal: float | None = Field(default=None, ge=0)
    protein_g: float | None = Field(default=None, ge=0)
    fat_g: float | None = Field(default=None, ge=0)
    carbs_g: float | None = Field(default=None, ge=0)
    predicted_label: str | None = None
    predicted_mass_g: float | None = None


class MealIn(BaseModel):
    meal_type: MealType = MealType.snack
    eaten_at: datetime | None = None
    note: str | None = Field(default=None, max_length=500)
    analysis_id: str | None = None
    items: list[MealItemIn] = Field(min_length=1)


class MealItemUpdate(BaseModel):
    food_class_id: int | None = None
    mass_g: float | None = Field(default=None, gt=0, lt=5000)


class MealItemOut(ORM):
    id: str = Field(validation_alias="public_id")      # opaque public id, not the DB key
    food_class_id: int | None
    name: str
    mass_g: float
    kcal: float
    protein_g: float
    fat_g: float
    carbs_g: float
    predicted_label: str | None
    predicted_mass_g: float | None
    is_corrected: bool


class MealOut(ORM):
    id: str                                             # Meal.public_id
    meal_type: MealType
    eaten_at: datetime
    note: str | None
    analysis_id: str | None
    items: list[MealItemOut]
    totals: dict
    image_url: str | None = None


class DayStats(BaseModel):
    date: date
    kcal: float
    protein_g: float
    fat_g: float
    carbs_g: float
    mass_g: float
    meals: int
