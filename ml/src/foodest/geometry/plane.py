"""Support plane estimation and alignment. See package docstring for attribution."""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class Plane:
    normal: np.ndarray   # unit vector, oriented towards the camera (n . p0 < 0 for p0 on plane)
    d: float             # plane: n . p + d = 0
    inlier_ratio: float
    rmse_m: float

    def signed_distance(self, pts: np.ndarray) -> np.ndarray:
        """Height above the plane (positive = towards the camera)."""
        return pts @ self.normal + self.d

    def to_dict(self) -> dict:
        tilt = float(np.degrees(np.arccos(abs(self.normal[2]))))
        return {
            "normal": [round(float(x), 4) for x in self.normal],
            "d": round(float(self.d), 4),
            "camera_tilt_deg": round(tilt, 1),
            "inlier_ratio": round(self.inlier_ratio, 3),
            "rmse_mm": round(self.rmse_m * 1000, 2),
        }


def support_ring_mask(food_mask: np.ndarray, inner_px: int, outer_px: int,
                      exclude: np.ndarray | None = None) -> np.ndarray:
    """Pixels in a ring around the food: they belong to the plate / table the food stands on."""
    k_in = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * inner_px + 1,) * 2)
    k_out = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * outer_px + 1,) * 2)
    m = food_mask.astype(np.uint8)
    ring = cv2.dilate(m, k_out).astype(bool) & ~cv2.dilate(m, k_in).astype(bool)
    if exclude is not None:
        ring &= ~exclude
    return ring


def _plane_from_3(p: np.ndarray) -> tuple[np.ndarray, float] | None:
    n = np.cross(p[1] - p[0], p[2] - p[0])
    norm = np.linalg.norm(n)
    if norm < 1e-12:
        return None
    n = n / norm
    return n, -float(n @ p[0])


def fit_plane_ransac(points: np.ndarray, threshold_m: float = 0.004, iters: int = 300,
                     rng: np.random.Generator | None = None) -> Plane:
    """RANSAC plane fit + least-squares refinement on inliers (Nx3, metres)."""
    if len(points) < 3:
        raise ValueError("not enough support points to fit a plane")
    rng = rng or np.random.default_rng(0)
    best_inl, best = None, None
    for _ in range(iters):
        cand = _plane_from_3(points[rng.choice(len(points), 3, replace=False)])
        if cand is None:
            continue
        n, d = cand
        inl = np.abs(points @ n + d) < threshold_m
        if best_inl is None or inl.sum() > best_inl.sum():
            best_inl, best = inl, (n, d)
    if best is None:
        raise ValueError("RANSAC failed (degenerate points)")
    # refine: SVD on inliers
    p = points[best_inl]
    c = p.mean(axis=0)
    _, _, vt = np.linalg.svd(p - c, full_matrices=False)
    n = vt[-1]
    d = -float(n @ c)
    # orient towards the camera (origin): origin must be on the positive side
    if d < 0:
        n, d = -n, -d
    res = p @ n + d
    return Plane(normal=n, d=d, inlier_ratio=float(best_inl.mean()), rmse_m=float(np.sqrt(np.mean(res ** 2))))


def align_to_plane(points: np.ndarray, plane: Plane) -> np.ndarray:
    """Rotate/translate points so the plane becomes z=0 and its normal is +z (Rodrigues)."""
    n = plane.normal
    z = np.array([0.0, 0.0, 1.0])
    v = np.cross(n, z)
    s, c = np.linalg.norm(v), float(n @ z)
    if s < 1e-9:
        R = np.eye(3) if c > 0 else np.diag([1.0, -1.0, -1.0])
    else:
        vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
        R = np.eye(3) + vx + vx @ vx * ((1 - c) / s ** 2)
    p0 = -plane.d * n  # closest plane point to origin
    return (points - p0) @ R.T
