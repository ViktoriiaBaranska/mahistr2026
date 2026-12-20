"""Geometry + volume on a synthetic ray-cast scene with known answer (no ML models needed)."""
import numpy as np
import pytest

from foodest.geometry import backproject, fit_plane_ransac, align_to_plane, support_ring_mask, sor_filter
from foodest.scale import measure_plate_diameter
from foodest.types import Intrinsics
from foodest.volume import elevation_grid, delaunay_alpha


def render_box_scene(tilt_deg=30.0, dist=0.40, box=(0.10, 0.10, 0.04), w=640, h=480, hfov=65.0):
    """Camera at origin looks at a table plane `dist` away (along the optical axis), tilted by `tilt_deg`.
    A box of size `box` (m) stands on the table at the optical-axis intersection. Returns depth, mask, K, plane."""
    K = Intrinsics.from_fov(w, h, hfov)
    t = np.deg2rad(tilt_deg)
    n = np.array([0.0, np.sin(t), -np.cos(t)])          # table normal pointing to camera
    c = np.array([0.0, 0.0, dist])                       # table point on optical axis
    d = -n @ c
    # in-plane axes
    e1 = np.array([1.0, 0.0, 0.0])
    e2 = np.cross(n, e1)
    u, v = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5)
    rays = np.stack([(u - K.cx) / K.fx, (v - K.cy) / K.fy, np.ones_like(u)], -1)
    t_table = -d / (rays @ n)
    depth = t_table.copy()
    mask = np.zeros((h, w), bool)
    # top face plane: n.p + d - hz = 0
    hz = box[2]
    t_top = -(d - hz) / (rays @ n)
    p_top = rays * t_top[..., None]
    a = (p_top - c) @ e1
    b = (p_top - c) @ e2
    hit = (np.abs(a) <= box[0] / 2) & (np.abs(b) <= box[1] / 2)
    depth[hit] = t_top[hit]
    mask[hit] = True
    return depth.astype(np.float32), mask, K, (n, d)


@pytest.mark.parametrize("tilt", [0.0, 30.0, 45.0])
@pytest.mark.parametrize("method", [elevation_grid, delaunay_alpha])
def test_box_volume(tilt, method):
    """Pure geometry on clean data (no outlier filter): known 400 ml box."""
    depth, mask, K, _ = render_box_scene(tilt_deg=tilt)
    cloud = backproject(depth, K)
    ring = support_ring_mask(mask, 8, 60)
    plane = fit_plane_ransac(cloud[ring], threshold_m=0.002)
    assert plane.inlier_ratio > 0.99
    assert abs(np.degrees(np.arccos(abs(plane.normal[2]))) - tilt) < 0.5
    aligned = align_to_plane(cloud[mask], plane)
    assert np.allclose(np.median(aligned[:, 2]), 0.04, atol=1e-3)
    vol, hmax = method(aligned)
    # both are within ~3 % on clean data (R-001); the earlier "-3..-5 % bias" of delaunay_alpha was caused by SOR
    rel = 0.03 if method is elevation_grid else 0.04
    assert vol * 1e6 == pytest.approx(400.0, rel=rel)
    assert hmax == pytest.approx(0.04, abs=1e-3)


@pytest.mark.parametrize("tilt", [0.0, 30.0, 45.0])
def test_sor_with_flying_pixels(tilt):
    """2 % 'flying pixels' (+4..7 % volume without filtering) are removed by SOR -> within 3 %."""
    depth, mask, K, _ = render_box_scene(tilt_deg=tilt)
    cloud = backproject(depth, K)
    plane = fit_plane_ransac(cloud[support_ring_mask(mask, 8, 60)], threshold_m=0.002)
    pts = cloud[mask]
    rng = np.random.default_rng(0)
    n = int(0.02 * len(pts))
    noisy = np.vstack([pts, pts[rng.choice(len(pts), n)] + rng.normal(0, 0.02, (n, 3))])
    vol, _ = elevation_grid(align_to_plane(noisy[sor_filter(noisy)], plane))
    assert vol * 1e6 == pytest.approx(400.0, rel=0.03)


def test_heights_positive_towards_camera():
    depth, mask, K, _ = render_box_scene(tilt_deg=20)
    cloud = backproject(depth, K)
    plane = fit_plane_ransac(cloud[~mask])
    assert plane.signed_distance(cloud[mask]).mean() > 0


def test_plate_diameter_on_tilted_plane():
    """A 'plate' disc of 26 cm drawn on the tilted table must measure 26 cm despite perspective."""
    w, h, tilt = 800, 600, 40.0
    depth, _, K, (n, d) = render_box_scene(tilt_deg=tilt, w=w, h=h, box=(0, 0, 0.0))
    cloud = backproject(depth, K)
    c = np.array([0.0, 0.0, 0.40])
    plate_mask = np.linalg.norm(cloud - c, axis=-1) <= 0.13
    plane = fit_plane_ransac(cloud[~plate_mask | plate_mask])
    diam = measure_plate_diameter(plate_mask, cloud, plane)
    assert diam == pytest.approx(0.26, rel=0.02)


def test_footprint_area_disk_and_relief_volume():
    """R-012: footprint area of a 10 cm disk (any heights) ~ 78.5 cm^2; relief guard policies."""
    from foodest.volume import footprint_area, relief_volume
    rng = np.random.default_rng(0)
    xy = rng.uniform(-0.05, 0.05, (60000, 2))
    xy = xy[np.hypot(xy[:, 0], xy[:, 1]) <= 0.05]
    pts = np.c_[xy, np.zeros(len(xy))]                      # completely flat relief
    area = footprint_area(pts, 2.0) * 1e4
    assert abs(area - np.pi * 25) / (np.pi * 25) < 0.03
    assert relief_volume(5.0, area, 1.0, "off") == (5.0, "relief")
    v, src = relief_volume(5.0, area, 1.0, "replace", 0.5)
    assert src == "prior" and abs(v - area) < 1e-9          # flat -> area x thickness
    assert relief_volume(80.0, area, 1.0, "replace", 0.5) == (80.0, "relief")   # mean 1.02 cm >= 0.5 cm
    v, src = relief_volume(5.0, area, 2.0, "floor", 0.5)
    assert src == "prior" and abs(v - area) < 1e-9
