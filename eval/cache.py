"""Disk cache for expensive per-image results (depth maps, detections) used by notebooks / eval.

Cache dir: eval/runs/cache/ (not in git). Delete it to recompute.
"""
from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "eval" / "runs" / "cache"


def _path(kind: str, key: str, ext: str) -> Path:
    p = CACHE / kind / f"{key}.{ext}"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def cached_depth(depth_model, model_name: str, key: str, rgb: np.ndarray) -> tuple[np.ndarray, float | None]:
    p = _path(f"depth_{model_name}", key, "npz")
    if p.exists():
        z = np.load(p)
        return z["depth"].astype(np.float32), (float(z["focal"]) if z["focal"] > 0 else None)
    depth, focal = depth_model.predict(rgb)
    np.savez_compressed(p, depth=depth.astype(np.float16), focal=focal or -1.0)
    return depth, focal


def cached_raw_detections(pipe, key: str, image) -> tuple[list, list]:
    """GDINO + SAM masks BEFORE the food dedupe (R-014), unclassified: lets notebooks compare dedupe rules."""
    p = _path("detections_raw", key, "pkl")
    if p.exists():
        return pickle.loads(p.read_bytes())
    from foodest.pipeline import load_image
    seg = pipe.segmenter
    rgb, _ = load_image(image, pipe.cfg.max_side)
    orig = seg._dedupe_food
    seg._dedupe_food = lambda foods, plates=None, **kw: foods
    try:
        foods, plates = seg.predict(rgb)
    finally:
        seg._dedupe_food = orig
    p.write_bytes(pickle.dumps((foods, plates)))
    return foods, plates


def cached_detections(pipe, key: str, image) -> tuple[list, list]:
    """Segmentation + classification once per image (pipeline.analyze with the depth model skipped)."""
    p = _path("detections", key, "pkl")
    if p.exists():
        return pickle.loads(p.read_bytes())
    from foodest.pipeline import load_image
    rgb, _ = load_image(image, pipe.cfg.max_side)
    foods, plates = pipe.segmenter.predict(rgb)
    pipe.classifier(rgb, foods)
    p.write_bytes(pickle.dumps((foods, plates)))
    return foods, plates


def fill_invalid(depth: np.ndarray) -> np.ndarray:
    """Fill zero / invalid depth pixels with the nearest valid value (RealSense holes)."""
    bad = ~np.isfinite(depth) | (depth <= 0)
    if not bad.any():
        return depth
    _, (ii, jj) = ndimage.distance_transform_edt(bad, return_indices=True)
    return depth[ii, jj]
