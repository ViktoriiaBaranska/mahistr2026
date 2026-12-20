"""Compact point-cloud export for the 3D viewer (web / mobile).

Status: own

Binary format "FCLD" v1 (little endian):
    char[4]  magic "FCLD"
    uint32   version = 1
    uint32   N (points)
    int16    xyz[N*3]   millimetres, frame aligned to the main container's reference plane:
                        x, y in that plane (centred on the food), z = height above the plate floor
    uint8    rgb[N*3]
    int8     label[N]   -1 background, -2 container (plate/bowl), k >= 0 food item index (= result.items[k])
"""
from __future__ import annotations

import struct
from pathlib import Path

import cv2
import numpy as np

from .geometry import align_to_plane


def export_cloud(path: str | Path, cloud: np.ndarray, rgb: np.ndarray, foods: list, plates: list,
                 containers: list, max_points: int = 60000, margin: float = 0.06) -> int:
    """`containers`: list of (food_detection, Container) in result.items order. Returns number of points."""
    if not containers:
        return 0
    h, w = rgb.shape[:2]
    food_union = np.logical_or.reduce([f.mask for f, _ in containers])
    region = food_union.copy()
    for p in plates:
        region |= p.mask
    k = max(3, int(margin * np.hypot(w, h)))
    region = cv2.dilate(region.astype(np.uint8), np.ones((k, k), np.uint8)).astype(bool)

    label = np.full((h, w), -1, np.int8)
    for p in plates:
        label[p.mask] = -2
    for i, (f, _) in enumerate(containers):
        label[f.mask] = i

    step = max(1, int(np.ceil(np.sqrt(region.sum() / max_points))))
    sel = np.zeros((h, w), bool)
    sel[::step, ::step] = True
    sel &= region & np.isfinite(cloud).all(axis=-1)
    sel |= food_union & (np.add.outer(np.arange(h) % max(1, step // 2), np.arange(w) % max(1, step // 2)) == 0)  # denser food

    main = max(containers, key=lambda fc: fc[0].mask.sum())[1]
    pts = align_to_plane(cloud[sel], main.reference)
    pts[:, 2] -= main.floor if main.kind == "plate" else 0.0
    food_pts = align_to_plane(cloud[food_union], main.reference)[:, :2]
    pts[:, :2] -= np.median(food_pts, axis=0)
    keep = np.all(np.abs(pts) < 0.6, axis=1)
    pts, cols, labs = pts[keep], rgb[sel][keep], label[sel][keep]

    xyz = np.clip(np.round(pts * 1000), -32000, 32000).astype("<i2")
    with open(path, "wb") as fh:
        fh.write(b"FCLD")
        fh.write(struct.pack("<II", 1, len(xyz)))
        fh.write(xyz.tobytes())
        fh.write(cols.astype(np.uint8).tobytes())
        fh.write(labs.astype(np.int8).tobytes())
    return len(xyz)
