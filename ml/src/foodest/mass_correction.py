"""Variant E (R-015): learned multiplicative correction of the total mass.

The geometric estimate has a photo-dependent bias (far shots: thin relief, small plate in frame; R-010 / R-012).
A small regression on features the pipeline already computes predicts log(true / predicted) mass; the factor is
applied to every item's mass and nutrients (volume stays as measured). The model is stored as plain JSON
(standardisation + linear coefficients) so inference needs no sklearn.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

FEATURES = ["log_mass", "log_area", "mean_h", "prior_frac", "t_mean", "dist_m", "plate_frac", "food_frac",
            "scale_assumed", "n_items"]


def features(result, food_px: int, plate_px: int, img_px: int) -> dict[str, float]:
    """Image-level features from an AnalysisResult (+ mask sizes from the segmentation)."""
    it = result.items
    mass = sum(i.mass_g for i in it)
    area = sum(i.area_cm2 for i in it)
    vol = sum(i.volume_measured_ml for i in it)
    prior = sum(i.mass_g for i in it if i.volume_source == "prior")
    sc = result.scale or {}
    dist = (sc.get("median_food_depth_m_unscaled") or 0.0) * (sc.get("factor") or 1.0)
    return {
        "log_mass": math.log1p(mass),
        "log_area": math.log1p(area),
        "mean_h": vol / area if area > 0 else 0.0,
        "prior_frac": prior / mass if mass > 0 else 0.0,
        "t_mean": sum(i.thickness_prior_cm * i.area_cm2 for i in it) / area if area > 0 else 0.0,
        "dist_m": dist,
        "plate_frac": plate_px / img_px,
        "food_frac": food_px / img_px,
        "scale_assumed": float(sc.get("method") in ("plate_assumed", "typical_plate", "bowl_assumed", "distance_prior")),
        "n_items": float(len(it)),
    }


class MassCorrection:
    def __init__(self, path: str | Path):
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        assert d["features"] == FEATURES, "feature list changed - retrain (notebook 14)"
        self.mean, self.std = np.array(d["mean"]), np.array(d["std"])
        self.coef, self.intercept = np.array(d["coef"]), float(d["intercept"])
        self.clip = float(d.get("clip_log", 1.5))
        self.name = Path(path).stem

    def log_factor(self, f: dict[str, float]) -> float:
        x = (np.array([f[k] for k in FEATURES]) - self.mean) / self.std
        return float(np.clip(x @ self.coef + self.intercept, -self.clip, self.clip))

    def apply(self, result, f: dict[str, float]) -> float:
        k = math.exp(self.log_factor(f))
        for i in result.items:
            for a in ("mass_g", "kcal", "protein_g", "fat_g", "carbs_g"):
                setattr(i, a, getattr(i, a) * k)
        result.scale["mass_correction"] = round(k, 3)
        return k


def save(path: str | Path, mean, std, coef, intercept, meta: dict | None = None, clip_log: float = 1.5) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps({"features": FEATURES, "mean": list(map(float, mean)), "std": list(map(float, std)),
                                      "coef": list(map(float, coef)), "intercept": float(intercept),
                                      "clip_log": clip_log, "meta": meta or {}}, indent=1), encoding="utf-8")
