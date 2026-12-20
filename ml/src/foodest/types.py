"""Shared data types of the pipeline.

Status: own
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any

import numpy as np


@dataclass
class Intrinsics:
    """Pinhole camera intrinsics in pixels of the image the depth map refers to."""
    fx: float
    fy: float
    cx: float
    cy: float
    source: str = "fov_default"  # exif | fov_default | model

    @classmethod
    def from_fov(cls, width: int, height: int, hfov_deg: float, source: str = "fov_default") -> "Intrinsics":
        f = (width / 2.0) / np.tan(np.deg2rad(hfov_deg) / 2.0)
        return cls(fx=f, fy=f, cx=width / 2.0, cy=height / 2.0, source=source)


@dataclass
class Detection:
    """One region found by the segmentation stage (M1)."""
    kind: str                 # "food" | "plate"
    mask: np.ndarray          # bool HxW
    bbox: tuple[int, int, int, int]  # x1, y1, x2, y2
    score: float
    label: str | None = None          # food class (after classification)
    label_conf: float | None = None
    top_k: list[tuple[str, float]] = field(default_factory=list)


@dataclass
class ItemResult:
    label: str
    label_conf: float
    top_k: list[tuple[str, float]]
    bbox: tuple[int, int, int, int]
    area_px: int
    volume_ml: float
    density_g_ml: float
    mass_g: float
    kcal: float
    protein_g: float
    fat_g: float
    carbs_g: float
    volume_method: str
    max_height_cm: float
    nutrition_matched: bool
    # relief check (R-012): measured mean height vs the class thickness prior
    area_cm2: float = 0.0
    mean_height_cm: float = 0.0
    thickness_prior_cm: float = 0.0
    volume_measured_ml: float = 0.0
    volume_source: str = "relief"      # relief | prior (relief too flat / inverted -> area x thickness prior)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["top_k"] = [{"label": l, "conf": round(c, 4)} for l, c in self.top_k]
        for k, v in d.items():
            if isinstance(v, float):
                d[k] = round(v, 2)
        return d


@dataclass
class AnalysisResult:
    items: list[ItemResult]
    scale: dict[str, Any]
    plane: dict[str, Any]
    intrinsics: dict[str, Any]
    timings_ms: dict[str, float]
    pipeline_version: str
    warnings: list[str] = field(default_factory=list)
    artifacts: dict[str, str] = field(default_factory=dict)

    @property
    def totals(self) -> dict[str, float]:
        keys = ["mass_g", "volume_ml", "kcal", "protein_g", "fat_g", "carbs_g"]
        return {k: round(sum(getattr(i, k) for i in self.items), 2) for k in keys}

    def to_dict(self) -> dict[str, Any]:
        return {
            "pipeline_version": self.pipeline_version,
            "items": [i.to_dict() for i in self.items],
            "totals": self.totals,
            "scale": self.scale,
            "plane": self.plane,
            "intrinsics": self.intrinsics,
            "timings_ms": {k: round(v, 1) for k, v in self.timings_ms.items()},
            "warnings": self.warnings,
            "artifacts": self.artifacts,
        }
