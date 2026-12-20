"""M3 Scale: check / correct the metric scale with a reference object (plate).

Status: modified (idea)
Source: AlexGraikos/food_volume_estimation (MIT), volume_estimator.py:estimate_volume — idea of
  "measured plate diameter in 3D vs. known prior diameter -> scaling factor".
Changes: the plate comes from the segmentation mask (not from the ellipse detector), its rim is
  projected onto the fitted support plane and an ellipse is fitted there in metric units, so the
  measurement is perspective-free; without a prior we only report the measured diameter as a sanity check.
"""
from __future__ import annotations

import cv2
import numpy as np

from ..geometry import Plane, align_to_plane

TYPICAL_PLATE_CM = (15.0, 32.0)


def measure_plate_diameter(plate_mask: np.ndarray, cloud: np.ndarray, plane: Plane) -> float | None:
    """Plate diameter in metres measured on the support plane (major axis of the fitted ellipse)."""
    m = plate_mask.astype(np.uint8)
    contours, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return None
    cnt = max(contours, key=cv2.contourArea)[:, 0, :]  # (N, 2) as x, y
    if len(cnt) < 20:
        return None
    pts = cloud[cnt[:, 1], cnt[:, 0]]
    pts = pts[np.isfinite(pts).all(axis=1) & (pts[:, 2] > 0)]
    if len(pts) < 20:
        return None
    xy_mm = (align_to_plane(pts, plane)[:, :2] * 1000.0).astype(np.float32)
    (_, _), (a, b), _ = cv2.fitEllipse(xy_mm)
    return float(max(a, b)) / 1000.0


DEFAULT_DIAMETER_CM = {"plate": 25.0, "bowl": 15.0}
CAMERA_DISTANCE_PRIOR_M = 0.40


def decide_scale(rim_diameter_m: float | None, kind: str | None, prior_cm: float | None,
                 median_depth_m: float) -> tuple[float, dict, list[str]]:
    """Global metric scale factor applied to the whole point cloud.

    Metric depth models trained on room-scale scenes overestimate close-up distances (observed ~2-4x on
    table-top photos), so their absolute scale is not trusted. Priority:
      1. rim measured + diameter given by the user        -> "plate_prior"
      2. rim measured, typical diameter for its kind      -> "plate_assumed"  (25 cm plate / 15 cm bowl)
      3. no container: typical camera distance (40 cm)    -> "distance_prior"
    """
    warnings: list[str] = []
    info: dict = {"rim_measured_cm_unscaled": round(rim_diameter_m * 100, 1) if rim_diameter_m else None,
                  "container_kind": kind, "median_food_depth_m_unscaled": round(median_depth_m, 3)}
    if rim_diameter_m:
        if prior_cm:
            s, method = (prior_cm / 100) / rim_diameter_m, "plate_prior"
        else:
            prior_cm = DEFAULT_DIAMETER_CM.get(kind or "plate", 25.0)
            s, method = (prior_cm / 100) / rim_diameter_m, "plate_assumed"
            warnings.append(f"{kind} diameter not given, assumed {prior_cm:g} cm - pass plate_diameter_cm for accuracy")
        info |= {"reference_cm": prior_cm}
    else:
        s, method = CAMERA_DISTANCE_PRIOR_M / median_depth_m, "distance_prior"
        warnings.append("no plate/bowl found: scale from a typical 40 cm camera distance (low accuracy)")
        if prior_cm:
            warnings.append("plate diameter given but no plate was found")
    info |= {"method": method, "factor": round(s, 4)}
    if not 0.05 < s < 5:
        warnings.append(f"scale factor {s:.2f} is implausible")
    return s, info, warnings
