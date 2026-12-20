"""Variant A — the legacy "pixel-area" estimate, kept only for comparison (stage 4).

Status: as-is (re-implemented 1:1 from _legacy/FoodCalorieEstimation/backend/app/segm/Test.py:getFoodWeightV2
and app/routes/food.py:api_calories, which in turn come from a third-party "Calories-Estimator" project).
The formula is dimensionally meaningless (area^3 / volume) and ignores depth — that is the point of the comparison.
"""
from __future__ import annotations

ID_CARD_W_CM = 8.56
ID_CARD_H_CM = 5.398


def legacy_pixel_weight(food_pixels: int, card_pixels: int, density: float = 1.38) -> float:
    """Legacy 'weight' (the value the old API reported before its extra /10)."""
    ref_pixels = card_pixels * 70  # magic constant from the legacy route
    food_size = (food_pixels / ref_pixels) * ID_CARD_H_CM * ID_CARD_W_CM
    reference_volume = ID_CARD_H_CM * ID_CARD_W_CM * 0.1
    return food_size ** 3 * density / reference_volume
