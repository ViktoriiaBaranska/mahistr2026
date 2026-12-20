"""Container (plate / bowl) model: reference plane and the surface the food rests on.

Status: own (paraboloid bowl model idea: docs/source/3D_Calorie_Estimation_Pipeline_UA.docx, stage 2)

Why the RIM plane: the plate rim is a real 3D circle, its points (sampled slightly inside the silhouette to
avoid depth bleeding) give a stable plane. Fitting a plane to the table or the plate floor is fragile: monocular
depth is noisy on dark / textureless tables and often bends plate floors.

Frames: heights are measured along the reference plane normal (positive towards the camera).
- plate: reference = rim plane; floor = median height of visible plate pixels next to the food (robust median,
  not a plane fit), so food height = z - floor.
- bowl:  reference = rim plane; floor(r) = -(depth) * (1 - (r/R)^2)  (paraboloid, 0 at the rim, -depth at centre),
  depth = rim height above the table minus the bowl foot.
- none / unreliable rim: reference = table plane around the item, floor = 0.
The kind is decided by the scale-free ratio rim height / rim diameter, so it works before metric scaling.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .plane import Plane, align_to_plane, fit_plane_ransac, support_ring_mask

BOWL_RATIO = 0.20         # fallback rule: rim height above table / D above this -> bowl
INTERIOR_BOWL_RATIO = 0.10  # main rule: visible interior depth below the rim / D (plates ~0.05, bowls > 0.15)
BOWL_FOOT_M = 0.006       # bowl inner bottom above the table
BOWL_DEFAULT_RATIO = 0.35 # depth/diameter if the table is unusable
PLATE_FLOOR_BELOW_RIM_M = 0.015
RIM_MIN_INLIERS = 0.6
RIM_MAX_ANGLE_DEG = 15.0


@dataclass
class Rim:
    center: np.ndarray   # (2,) xy in the frame it was measured in, metres
    radius: float
    height: float        # above the table, metres

    @property
    def ratio(self) -> float:
        return self.height / (2 * self.radius) if self.radius > 0 else 0.0


@dataclass
class Container:
    kind: str                    # plate | bowl | none
    reference: Plane             # plane heights are measured from
    reference_kind: str          # rim | table
    floor: float = 0.0           # plate: floor height in the reference frame
    bowl_depth: float = 0.0      # bowl: depth below the rim plane at the centre
    center: np.ndarray | None = None  # bowl centre / radius in the reference frame
    radius: float = 0.0
    rim: Rim | None = None
    kind_source: str = "default"   # interior | table_ratio | default

    @property
    def diameter(self) -> float | None:
        return 2 * self.radius if self.radius > 0 else None

    def base(self, xy: np.ndarray) -> np.ndarray:
        """Height of the surface the food rests on, for xy aligned to `reference` (N,2)."""
        if self.kind == "bowl" and self.center is not None and self.radius > 0:
            r = np.linalg.norm(xy - self.center, axis=1) / self.radius
            if self.reference_kind == "rim":
                return -self.bowl_depth * (1 - np.clip(r, 0, 1) ** 2)
            return BOWL_FOOT_M + (self.rim.height - BOWL_FOOT_M) * np.clip(r, 0, 1) ** 2
        return np.full(len(xy), self.floor)

    def to_dict(self) -> dict:
        d = {"kind": self.kind, "kind_source": self.kind_source, "reference": self.reference_kind,
             "reference_plane": self.reference.to_dict(), "floor_cm": round(self.floor * 100, 2),
             "diameter_cm": round(self.diameter * 100, 1) if self.diameter else None}
        if self.rim is not None:
            d |= {"rim_diameter_cm": round(self.rim.radius * 200, 1), "rim_height_cm": round(self.rim.height * 100, 2),
                  "rim_ratio": round(self.rim.ratio, 3)}
        if self.kind == "bowl":
            d["bowl_depth_cm"] = round(self.bowl_depth * 100, 2)
        return d


def fit_table_plane(cloud: np.ndarray, region: np.ndarray, exclude: np.ndarray, diag: float,
                    depth_scale: float, min_points: int = 300) -> Plane | None:
    """Table plane from a ring of pixels around `region` (container or food), excluding detections."""
    for inner, outer in ((0.01, 0.08), (0.01, 0.16), (0.0, 0.30)):
        ring = support_ring_mask(region, int(inner * diag), int(outer * diag), exclude=exclude)
        if ring.sum() >= min_points:
            return fit_plane_ransac(cloud[ring], threshold_m=max(0.002, 0.01 * depth_scale))
    return None


def _contour_pixels(mask: np.ndarray, erode_px: int = 0) -> np.ndarray | None:
    m = mask.astype(np.uint8)
    if erode_px:
        m = cv2.erode(m, np.ones((2 * erode_px + 1,) * 2, np.uint8))
    contours, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return None
    cnt = max(contours, key=cv2.contourArea)[:, 0, :]
    h, w = mask.shape
    cnt = cnt[(cnt[:, 0] > 1) & (cnt[:, 0] < w - 2) & (cnt[:, 1] > 1) & (cnt[:, 1] < h - 2)]  # drop frame-cut parts
    return cnt if len(cnt) >= 20 else None


def _ellipse(xy: np.ndarray) -> tuple[np.ndarray, float]:
    (cx, cy), (a, b), _ = cv2.fitEllipse(xy.astype(np.float32))
    return np.array([cx, cy]), max(a, b) / 2.0


def measure_rim(container_mask: np.ndarray, cloud: np.ndarray, table: Plane) -> Rim | None:
    """Rim in the TABLE frame: ellipse fit of the upper silhouette, height = 90th pct of contour heights."""
    cnt = _contour_pixels(container_mask)
    if cnt is None:
        return None
    pts = align_to_plane(cloud[cnt[:, 1], cnt[:, 0]], table)
    H = float(np.percentile(pts[:, 2], 90))
    top = pts[pts[:, 2] >= H - 0.35 * H] if H > 0 else pts
    c, r = _ellipse((top if len(top) >= 10 else pts)[:, :2])
    return Rim(center=c, radius=r, height=max(H, 0.0))


def fit_rim_plane(container_mask: np.ndarray, cloud: np.ndarray, depth_scale: float,
                  diag: float) -> tuple[Plane, np.ndarray] | None:
    """Plane through the rim points (sampled ~0.5 % of the diagonal inside the silhouette)."""
    cnt = _contour_pixels(container_mask, erode_px=max(2, int(0.005 * diag)))
    if cnt is None:
        return None
    pts = cloud[cnt[:, 1], cnt[:, 0]]
    return fit_plane_ransac(pts, threshold_m=max(0.002, 0.015 * depth_scale)), pts


def build_container(container_mask: np.ndarray | None, food_mask: np.ndarray, other_food: np.ndarray,
                    cloud: np.ndarray, table: Plane, diag: float, depth_scale: float,
                    kind_hint: str | None = None) -> Container:
    """Decide plate vs bowl and build the floor model.

    Kind is decided primarily from the visible container INTERIOR (container pixels that are neither food nor
    near the rim): plate floor lies ~1-2 cm below the rim (depth/diameter ~0.05), a bowl's visible inner wall
    is much deeper (>0.1). This is independent of what the container stands on (a plate on a board / tray /
    scale platform made the old "rim height above table" rule call every plate a bowl, see R-003).
    Fallback when the interior is hidden (full bowl): rim height above the table / diameter.
    `kind_hint="bowl"` (the dish is a soup, R-014): a full bowl seen from the side shows the soup surface right at
    the rim and looks like a plate; the hint only upgrades plate -> bowl, never the other way.
    """
    if container_mask is None:
        return Container(kind="none", reference=table, reference_kind="table")
    rim = measure_rim(container_mask, cloud, table)

    rp = fit_rim_plane(container_mask, cloud, depth_scale, diag)
    rim_ok = False
    if rp is not None:
        rim_plane, rim_pts = rp
        # no angle check against the table: the table itself is the least reliable plane in the scene
        rim_ok = rim_plane.inlier_ratio >= RIM_MIN_INLIERS

    all_food = food_mask | other_food
    ring = support_ring_mask(food_mask, int(0.01 * diag), int(0.06 * diag), exclude=all_food) & container_mask
    if rim_ok:
        ref, ref_kind = rim_plane, "rim"
    else:
        # local plate floor next to the food is a far better support than the table around the container
        ref, ref_kind = table, "table"
        if ring.sum() >= 300:
            fp = fit_plane_ransac(cloud[ring], threshold_m=max(0.002, 0.01 * depth_scale))
            if fp.inlier_ratio >= 0.5:
                ref, ref_kind = fp, "plate_floor"
    if rim_ok:
        center, radius = _ellipse(align_to_plane(rim_pts, rim_plane)[:, :2])
    elif rim is not None:
        center, radius = rim.center, rim.radius
    else:
        center, radius = None, 0.0

    # visible interior: container pixels away from the rim and from food
    k = max(3, int(0.03 * diag))
    inner = cv2.erode(container_mask.astype(np.uint8), np.ones((2 * k + 1,) * 2, np.uint8)).astype(bool)
    interior = inner & ~cv2.dilate(all_food.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    kind, source, interior_depth = "plate", "default", None
    if rim_ok and radius > 0 and interior.sum() >= 200:
        hz = align_to_plane(cloud[interior], rim_plane)[:, 2]
        interior_depth = float(max(-np.median(hz), 0.0))
        deepest = float(max(-np.percentile(hz, 10), 0.0))
        kind = "bowl" if interior_depth / (2 * radius) > INTERIOR_BOWL_RATIO else "plate"
        source = "interior"
    elif rim_ok and radius > 0:
        # interior hidden (full container): a bowl's food surface lies well below the rim
        hf = align_to_plane(cloud[food_mask], rim_plane)[:, 2]
        below = float(max(-np.median(hf), 0.0))
        kind = "bowl" if below / (2 * radius) > INTERIOR_BOWL_RATIO / 2 else "plate"
        source = "food_below_rim"
        interior_depth = deepest = below + BOWL_DEFAULT_RATIO * 2 * radius * 0.5
    elif rim is not None and ref_kind == "table":
        kind = "bowl" if rim.ratio > BOWL_RATIO else "plate"
        source = "table_ratio"

    if kind_hint == "bowl" and kind == "plate":
        kind, source = "bowl", "dish_hint"

    if kind == "plate":
        default = -PLATE_FLOOR_BELOW_RIM_M if rim_ok else 0.0
        floor = default
        if ring.sum() >= 100:
            floor = float(np.median(align_to_plane(cloud[ring], ref)[:, 2]))
            floor = float(np.clip(floor, default - 0.03, default + 0.01))
        c = Container(kind="plate", reference=ref, reference_kind=ref_kind, floor=floor, rim=rim,
                      center=center, radius=radius)
        c.kind_source = source
        return c

    # bowl: depth from the visible interior if possible, else rim height above the table
    if source == "interior":
        # fit the paraboloid h(r) = -D * (1 - (r/R)^2) to the visible inner wall and extrapolate to the (hidden)
        # centre; the deepest *visible* point underestimates D when food covers the bottom (notebook 00)
        pts = align_to_plane(cloud[interior], rim_plane)
        q = 1 - np.clip(np.linalg.norm(pts[:, :2] - center, axis=1) / radius, 0, 1) ** 2
        d_fit = float(-(pts[:, 2] * q).sum() / max((q * q).sum(), 1e-9)) if (q > 0.3).sum() > 50 else 0.0
        depth = max(deepest, interior_depth, min(d_fit, 2 * radius))
    elif source == "food_below_rim":
        depth = max(deepest, interior_depth)
    elif source == "dish_hint":
        depth = max(interior_depth or 0.0, BOWL_DEFAULT_RATIO * 2 * radius)
    else:
        depth = (rim.height - BOWL_FOOT_M) if rim is not None else 0.0
        if depth < 0.01 and radius > 0:
            depth = BOWL_DEFAULT_RATIO * 2 * radius
    c = Container(kind="bowl", reference=ref, reference_kind=ref_kind, bowl_depth=depth,
                  center=center, radius=radius, rim=rim)
    c.kind_source = source
    return c
