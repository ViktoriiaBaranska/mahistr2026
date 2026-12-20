"""Back-projection and outlier filtering. See package docstring for attribution."""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from ..types import Intrinsics


def backproject(depth: np.ndarray, K: Intrinsics) -> np.ndarray:
    """Depth map (HxW, metres, z-depth) -> point cloud HxWx3 in camera coordinates.

    Camera frame: x right, y down, z forward (OpenCV convention).
    """
    h, w = depth.shape
    u, v = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    z = depth.astype(np.float32)
    x = (u - K.cx) / K.fx * z
    y = (v - K.cy) / K.fy * z
    return np.stack([x, y, z], axis=-1)


def sor_filter(points: np.ndarray, k: int = 16, z_max: float = 2.0) -> np.ndarray:
    """Statistical outlier removal. Returns a boolean inlier mask for `points` (Nx3).

    A point is an outlier if its mean distance to the k nearest neighbours is more than
    `z_max` standard deviations above the mean of that statistic.
    """
    n = len(points)
    if n <= k + 1:
        return np.ones(n, dtype=bool)
    tree = cKDTree(points)
    d, _ = tree.query(points, k=k + 1)  # first neighbour is the point itself
    md = d[:, 1:].mean(axis=1)
    std = md.std()
    if std == 0:
        return np.ones(n, dtype=bool)
    return (md - md.mean()) / std < z_max
