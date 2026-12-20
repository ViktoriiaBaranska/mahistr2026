"""M6 Volume -> mass -> nutrients.

Status: own
Data: nutrition/food_classes.csv (default; built by ml/scripts/build_food_classes.py from food101.csv +
Nutrition5k ingredient values + manual Ukrainian dishes) or nutrition/food101.csv — per 100 g of the prepared dish + bulk density (g/ml of occupied volume,
i.e. already includes air gaps / porosity). Values are approximate typical values (USDA FDC-style
prepared dishes, FAO/INFOODS-style densities) and must be refined; they replace the legacy
nutrition101.csv whose automatic USDA lookup produced wrong rows (e.g. steak 111 g carbs, sushi 14 kcal).
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from importlib import resources

DEFAULT_DENSITY = 0.8
DEFAULT_THICKNESS_CM = 2.0   # used when a label has no row / no thickness prior


@dataclass
class NutritionRow:
    label: str
    name_uk: str
    kcal_100g: float
    protein_g: float
    fat_g: float
    carbs_g: float
    density_g_ml: float
    group: str
    thickness_cm: float = DEFAULT_THICKNESS_CM   # typical mean portion height above the plate (R-012)


class NutritionTable:
    def __init__(self, path: str | None = None):
        if path:
            f = open(path, encoding="utf-8")
        else:
            f = resources.files(__package__).joinpath("food_classes.csv").open(encoding="utf-8")
        with f:
            rows = list(csv.DictReader(f))
        self.rows = {
            r["label"]: NutritionRow(r["label"], r["name_uk"], float(r["kcal_100g"]), float(r["protein_g"]),
                                     float(r["fat_g"]), float(r["carbs_g"]), float(r["density_g_ml"]), r["group"],
                                     float(r.get("thickness_cm") or DEFAULT_THICKNESS_CM))
            for r in rows
        }

    @staticmethod
    def _norm(label: str) -> str:
        return label.strip().lower().replace(" ", "_").replace("-", "_")

    def get(self, label: str) -> NutritionRow | None:
        return self.rows.get(self._norm(label))

    def thickness_cm(self, label: str) -> float:
        row = self.get(label)
        return row.thickness_cm if row else DEFAULT_THICKNESS_CM

    def compute(self, label: str, volume_ml: float) -> dict:
        row = self.get(label)
        matched = row is not None
        density = row.density_g_ml if row else DEFAULT_DENSITY
        mass = volume_ml * density
        k = mass / 100.0
        return {
            "density_g_ml": density,
            "mass_g": mass,
            "kcal": row.kcal_100g * k if row else 0.0,
            "protein_g": row.protein_g * k if row else 0.0,
            "fat_g": row.fat_g * k if row else 0.0,
            "carbs_g": row.carbs_g * k if row else 0.0,
            "name_uk": row.name_uk if row else None,
            "nutrition_matched": matched,
        }
