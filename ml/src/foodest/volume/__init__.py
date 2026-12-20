"""M5 Volume: integrate food height above the support plane.

Two methods, both operate on food points already aligned so the plane is z=0 (see geometry.align_to_plane):

- elevation_grid (own): 2.5D elevation map on a regular grid (cell = `cell_mm`), median height per cell,
  small holes in the footprint are closed and filled from the nearest cell; V = sum(h * cell_area).
- delaunay_alpha (modified): Status: modified. On clean synthetic data equivalent to elevation_grid (<=3 %, R-001).
  Source: AlexGraikos/food_volume_estimation (MIT), point_cloud_utils.py:pc_to_volume.
  Changes: vectorised (no python loop over triangles), alpha given in metres, negative heights clipped.

Both measure the volume between the visible top surface and the plane, i.e. they assume the food has
no overhangs and stands on a flat support. Bowls/deep plates are underestimated (documented limitation).
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage
from scipy.spatial import Delaunay


def elevation_grid(points: np.ndarray, cell_mm: float = 2.0, close_iter: int = 2,
                   boundary_half: bool = True) -> tuple[float, float]:
    """Returns (volume_m3, max_height_m)."""
    if len(points) == 0:
        return 0.0, 0.0
    cell = cell_mm / 1000.0
    h = np.clip(points[:, 2], 0, None)
    pad = close_iter + 1  # margin so morphology does not erode cells at the array border
    ij = np.floor(points[:, :2] / cell).astype(np.int64)
    ij -= ij.min(axis=0) - pad
    shape = tuple(ij.max(axis=0) + 1 + pad)
    flat = np.ravel_multi_index(ij.T, shape)

    # median height per cell
    order = np.argsort(flat, kind="stable")
    flat_s, h_s = flat[order], h[order]
    uniq, start = np.unique(flat_s, return_index=True)
    med = np.array([np.median(seg) for seg in np.split(h_s, start[1:])])
    grid = np.full(shape, np.nan)
    grid.flat[uniq] = med

    occ = ~np.isnan(grid)
    if close_iter > 0:
        footprint = ndimage.binary_closing(occ, iterations=close_iter)
        footprint = ndimage.binary_fill_holes(footprint)
    else:
        footprint = occ
    if (footprint & ~occ).any():
        _, (ii, jj) = ndimage.distance_transform_edt(~occ, return_indices=True)
        filled = grid[ii, jj]
        grid = np.where(occ, grid, filled)
    grid = np.where(footprint, grid, 0.0)
    # boundary cells are on average only half covered by the object -> weight 1/2 (unbiased area; without it the
    # footprint is overestimated by ~half a cell per edge: +4 % for a 10 cm object at 2 mm cells, see notebook 00)
    weight = np.ones_like(grid)
    if boundary_half:
        edge = footprint & ~ndimage.binary_erosion(footprint)
        weight[edge] = 0.5
    return float(np.nansum(grid * weight) * cell * cell), float(np.nanmax(grid))


def footprint_area(points: np.ndarray, cell_mm: float = 2.0, close_iter: int = 2) -> float:
    """Area (m^2) of the item's footprint on the reference plane, same grid / closing / half-weighted boundary as
    `elevation_grid` (so volume / area = mean height). Independent of the measured heights."""
    if len(points) == 0:
        return 0.0
    cell = cell_mm / 1000.0
    pad = close_iter + 1
    ij = np.floor(points[:, :2] / cell).astype(np.int64)
    ij -= ij.min(axis=0) - pad
    occ = np.zeros(tuple(ij.max(axis=0) + 1 + pad), bool)
    occ[ij[:, 0], ij[:, 1]] = True
    fp = ndimage.binary_fill_holes(ndimage.binary_closing(occ, iterations=close_iter)) if close_iter > 0 else occ
    edge = fp & ~ndimage.binary_erosion(fp)
    return float((fp.sum() - 0.5 * edge.sum()) * cell * cell)


def delaunay_alpha(points: np.ndarray, alpha_m: float = 0.01) -> tuple[float, float]:
    """Returns (volume_m3, max_height_m). Prism volumes over Delaunay triangles with circumradius < alpha."""
    if len(points) < 3:
        return 0.0, 0.0
    xy = points[:, :2]
    h = np.clip(points[:, 2], 0, None)
    tri = Delaunay(xy).simplices
    a, b, c = xy[tri[:, 0]], xy[tri[:, 1]], xy[tri[:, 2]]
    la, lb, lc = np.linalg.norm(a - b, axis=1), np.linalg.norm(b - c, axis=1), np.linalg.norm(c - a, axis=1)
    area = 0.5 * np.abs((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1]))
    with np.errstate(divide="ignore", invalid="ignore"):
        circum_r = la * lb * lc / (4.0 * area)
    keep = (area > 0) & (circum_r < alpha_m)
    vol = np.sum(area[keep] * h[tri[keep]].mean(axis=1))
    return float(vol), float(h.max())


METHODS = {"elevation_grid": elevation_grid, "delaunay_alpha": delaunay_alpha}


def relief_volume(measured_ml: float, area_cm2: float, thickness_cm: float, policy: str = "off",
                  ratio: float = 0.5) -> tuple[float, str]:
    """Guard against flat / inverted relief (R-012). Returns (volume_ml, source) with source in {relief, prior}.

    off     - measured relief as is;
    replace - mean height (measured / area) below ratio * thickness -> area * thickness;
    floor   - max(measured, ratio * area * thickness).
    """
    if policy == "off" or area_cm2 <= 0 or thickness_cm <= 0:
        return measured_ml, "relief"
    if policy == "replace":
        if measured_ml / area_cm2 < ratio * thickness_cm:
            return area_cm2 * thickness_cm, "prior"
        return measured_ml, "relief"
    if policy == "floor":
        lo = ratio * area_cm2 * thickness_cm
        return (lo, "prior") if measured_ml < lo else (measured_ml, "relief")
    raise ValueError(f"unknown relief policy {policy!r}")
