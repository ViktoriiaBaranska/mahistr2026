"""Container model regressions (R-003): a plate standing on a raised platform must stay a 'plate'."""
import numpy as np
import pytest

from foodest.geometry import backproject, build_container, fit_table_plane, align_to_plane
from foodest.types import Intrinsics
from foodest.volume import elevation_grid


def render_top_down(heights_fn, w=640, h=480, Z0=0.45, f=470.0, h_max=0.12):
    """Top-down camera over a table at distance Z0; surface height h(x, y) in metres (x, y on the table).

    Exact ray casting of the height field: march along each ray (step 1 mm) to the first point below the surface,
    then refine by bisection. (A naive fixed-point iteration does not converge at vertical walls.)
    """
    K = Intrinsics(fx=f, fy=f, cx=w / 2, cy=h / 2)
    u, v = np.meshgrid(np.arange(w) + .5, np.arange(h) + .5)
    rx, ry = (u - K.cx) / f, (v - K.cy) / f

    def inside(z):  # True if the ray point at depth z is on/below the surface
        return z >= Z0 - heights_fn(rx * z, ry * z)

    lo = np.full(u.shape, Z0 - h_max - 0.001)
    hi = np.full(u.shape, np.nan)
    for z in np.arange(Z0 - h_max, Z0 + 0.0005, 0.001):
        hit = np.isnan(hi) & inside(np.full(u.shape, z))
        hi[hit] = z
        lo[np.isnan(hi)] = z
    hi = np.where(np.isnan(hi), Z0, hi)
    for _ in range(12):
        mid = (lo + hi) / 2
        ins = inside(mid)
        hi, lo = np.where(ins, mid, hi), np.where(ins, lo, mid)
    z = hi
    return z.astype(np.float32), K, rx * z, ry * z


@pytest.mark.parametrize("platform_m", [0.0, 0.06])
def test_plate_on_platform_is_plate_and_volume_ok(platform_m):
    R_PLATE, R_PLATFORM = 0.13, 0.16
    FLOOR, RIM = 0.006, 0.02
    BOX = (0.08, 0.08, 0.03)

    def heights(x, y):
        r = np.hypot(x, y)
        hgt = np.where(r <= R_PLATFORM, platform_m, 0.0)
        plate = r <= R_PLATE
        hgt = np.where(plate, platform_m + FLOOR + (RIM - FLOOR) * np.clip((r - 0.10) / 0.03, 0, 1), hgt)
        box = (np.abs(x) <= BOX[0] / 2) & (np.abs(y) <= BOX[1] / 2)
        return np.where(box, platform_m + FLOOR + BOX[2], hgt)

    depth, K, x, y = render_top_down(heights)
    r = np.hypot(x, y)
    container = r <= R_PLATE
    food = (np.abs(x) <= BOX[0] / 2) & (np.abs(y) <= BOX[1] / 2)
    cloud = backproject(depth, K)
    diag = float(np.hypot(*depth.shape))
    table = fit_table_plane(cloud, container, container, diag, float(np.median(depth)))
    cont = build_container(container, food, np.zeros_like(food), cloud, table, diag, float(np.median(depth)))
    assert cont.kind == "plate", cont.to_dict()
    a = align_to_plane(cloud[food], cont.reference)
    a[:, 2] -= cont.base(a[:, :2])
    vol_ml = elevation_grid(a)[0] * 1e6
    assert vol_ml == pytest.approx(BOX[0] * BOX[1] * BOX[2] * 1e6, rel=0.05), cont.to_dict()


def test_bowl_is_bowl():
    """Hemispherical-ish bowl (R 8 cm, depth 6 cm) with a small amount of food at the bottom."""
    R, D = 0.08, 0.06

    def heights(x, y):
        r = np.hypot(x, y)
        inside = r <= R
        bowl = D * (r / R) ** 2           # inner surface, rim at height D
        food = (r <= 0.03) * (0.012 + 0.0)  # flat food disc 1.2 cm above the bowl bottom
        return np.where(inside, np.maximum(bowl, food), 0.0)

    depth, K, x, y = render_top_down(heights)
    r = np.hypot(x, y)
    container, food = r <= R, r <= 0.03
    cloud = backproject(depth, K)
    diag = float(np.hypot(*depth.shape))
    table = fit_table_plane(cloud, container, container, diag, float(np.median(depth)))
    cont = build_container(container, food, np.zeros_like(food), cloud, table, diag, float(np.median(depth)))
    assert cont.kind == "bowl", cont.to_dict()
    # food disc r=3 cm, 1.2 cm above the bottom: V = pi*r^2*h - int_0^r 6cm*(s/8)^2 2*pi*s ds = 33.93 - 11.93 = 22.0 ml
    a = align_to_plane(cloud[food], cont.reference)
    a[:, 2] -= cont.base(a[:, :2])
    assert elevation_grid(a)[0] * 1e6 == pytest.approx(22.0, rel=0.3), cont.to_dict()


def test_soup_hint_upgrades_plate_to_bowl_only():
    """R-014: kind_hint='bowl' turns a plate-looking container into a bowl; it never turns a bowl into a plate."""
    def heights(x, y):
        r = np.hypot(x, y)
        hgt = np.where(r <= 0.13, 0.006 + 0.014 * np.clip((r - 0.10) / 0.03, 0, 1), 0.0)
        return np.where(r <= 0.08, 0.016, hgt)          # flat "soup surface" just below the rim
    depth, K, x, y = render_top_down(heights)
    r = np.hypot(x, y)
    container, food = r <= 0.13, r <= 0.08
    cloud = backproject(depth, K)
    diag = float(np.hypot(*depth.shape))
    table = fit_table_plane(cloud, container, container, diag, float(np.median(depth)))
    args = (container, food, np.zeros_like(food), cloud, table, diag, float(np.median(depth)))
    assert build_container(*args).kind == "plate"
    hinted = build_container(*args, kind_hint="bowl")
    assert hinted.kind == "bowl" and hinted.kind_source == "dish_hint" and hinted.bowl_depth > 0
