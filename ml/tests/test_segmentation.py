"""R-014: food-mask dedupe must drop a container detected as food and a 'wrapper' ring around a kept food,
but keep a dish with a small garnish on it."""
import numpy as np

from foodest.segmentation import GroundedSamSegmenter
from foodest.types import Detection


def disk(r, shape=(200, 200), c=(100, 100)):
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    return (yy - c[0]) ** 2 + (xx - c[1]) ** 2 <= r * r


def det(mask, kind="food"):
    ys, xs = np.nonzero(mask)
    return Detection(kind=kind, mask=mask.copy(), bbox=(xs.min(), ys.min(), xs.max(), ys.max()), score=0.5)


def test_bowl_and_wall_are_not_food():
    bowl, wall_and_soup, soup = disk(80), disk(60), disk(50)
    foods = [det(bowl), det(wall_and_soup), det(soup)]
    out = GroundedSamSegmenter._dedupe_food(foods, [det(disk(81), "plate")])
    assert len(out) == 1 and out[0].mask.sum() == soup.sum()


def test_dish_with_garnish_is_kept():
    rice, garnish = disk(60), disk(15, c=(90, 110))
    out = GroundedSamSegmenter._dedupe_food([det(rice), det(garnish)], [det(disk(90), "plate")])
    assert len(out) == 2
    assert out[1].mask.sum() == rice.sum() - garnish.sum()     # disjoint, rice keeps most of its area


def test_dish_filling_the_plate_is_kept():
    salad = disk(78)
    out = GroundedSamSegmenter._dedupe_food([det(salad)], [det(disk(80), "plate")])
    assert len(out) == 1


def test_bowl_mask_without_contents_is_dropped():
    """SAM often segments only the bowl body (ring), not the soup inside."""
    soup = disk(50)
    bowl_ring = disk(80) & ~disk(52)
    out = GroundedSamSegmenter._dedupe_food([det(bowl_ring), det(soup)], [det(bowl_ring, "plate")])
    assert len(out) == 1 and out[0].mask.sum() == soup.sum()
