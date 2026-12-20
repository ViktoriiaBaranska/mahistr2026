"""Food classes: seeding from the ML package CSV and nutrient computation for meal items."""
from __future__ import annotations

import csv
import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import PROJECT_DIR
from ..db.models import FoodClass

log = logging.getLogger("foodest.food_classes")
CSV_PATH = PROJECT_DIR / "ml" / "src" / "foodest" / "nutrition" / "food_classes.csv"


def seed_food_classes(db: Session, path: Path = CSV_PATH) -> int:
    """Insert new / update existing classes from the CSV (idempotent). Returns number of rows processed."""
    existing = {fc.label: fc for fc in db.scalars(select(FoodClass))}
    n = 0
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            vals = dict(name_uk=r["name_uk"], kcal_100g=float(r["kcal_100g"]), protein_g=float(r["protein_g"]),
                        fat_g=float(r["fat_g"]), carbs_g=float(r["carbs_g"]), density_g_ml=float(r["density_g_ml"]),
                        group=r.get("group", ""), source=r.get("source", ""))
            fc = existing.get(r["label"])
            if fc is None:
                db.add(FoodClass(label=r["label"], **vals))
            else:
                for k, v in vals.items():
                    setattr(fc, k, v)
            n += 1
    db.commit()
    log.info("food classes seeded: %d", n)
    return n


def nutrients(fc: FoodClass, mass_g: float) -> dict:
    k = mass_g / 100.0
    return dict(kcal=fc.kcal_100g * k, protein_g=fc.protein_g * k, fat_g=fc.fat_g * k, carbs_g=fc.carbs_g * k)
