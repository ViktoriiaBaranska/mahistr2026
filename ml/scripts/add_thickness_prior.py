"""Adds `thickness_cm` to food_classes.csv: typical MEAN height of a served portion above the plate
(= volume / footprint area, cm). Used as a prior when the measured relief is not trustworthy (R-012).

Values are hand-set from typical serving geometry (group default + per-dish overrides), NOT fitted to the
evaluation photos. Re-running keeps the file text otherwise unchanged.
"""
import csv
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "src/foodest/nutrition/food_classes.csv"

GROUP = {
    "baked": 3.0, "bread": 1.5, "cake": 5.0, "cheese": 1.5, "dairy": 2.0, "dessert": 3.5, "dip": 1.5, "dough": 2.0,
    "egg": 1.5, "fish": 1.8, "fried": 2.0, "fruit": 2.5, "grain": 2.0, "legume": 1.8, "meat": 1.8, "noodles": 2.5,
    "nuts": 1.2, "pasta": 2.5, "potato": 2.2, "protein": 2.0, "rice": 2.2, "salad": 2.5, "sandwich": 4.0,
    "seafood": 1.8, "soup": 3.5, "stew": 2.5, "veg": 2.0, "wrap": 2.5,
}
DISH = {
    # flat / thin
    "pizza": 1.0, "pancakes": 1.0, "blini": 0.8, "waffles": 1.5, "french_toast": 1.5, "bruschetta": 2.0,
    "garlic_bread": 2.0, "bread": 2.0, "omelette": 1.2, "fried_egg": 0.8, "beef_carpaccio": 0.4, "bacon": 0.5,
    "deruny": 1.2, "caprese_salad": 1.5, "chicken_quesadilla": 1.5, "sashimi": 1.2, "cucumber": 1.0,
    "lettuce": 1.5, "spinach": 1.5, "zucchini": 1.5, "peas": 1.5, "olives": 1.5, "carrot": 1.5, "blueberries": 1.5,
    "berries": 1.8, "syrnyky": 1.8,
    # tall / round
    "apple": 5.0, "orange": 5.0, "banana": 3.0, "tomato": 3.0, "boiled_egg": 3.0, "hamburger": 6.0,
    "club_sandwich": 5.0, "hot_dog": 4.0, "breakfast_burrito": 4.5, "filet_mignon": 3.5, "baby_back_ribs": 3.0,
    "prime_rib": 3.0, "chicken_wings": 2.5, "sausage": 2.5, "cup_cakes": 5.0, "cheesecake": 4.5, "ice_cream": 4.0,
    "frozen_yogurt": 4.0, "panna_cotta": 4.0, "macarons": 2.0, "creme_brulee": 2.5, "donuts": 3.0, "samosa": 3.0,
    "falafel": 3.0, "french_fries": 2.5, "spring_rolls": 2.5, "eggs_benedict": 3.5, "deviled_eggs": 2.5,
    "tuna_tartare": 3.0, "lasagna": 4.0, "macaroni_and_cheese": 3.0, "takoyaki": 3.0, "holubtsi": 3.5,
    "tacos": 3.0, "mussels": 3.0, "broccoli": 3.5, "cauliflower": 3.0, "brussels_sprouts": 2.5,
    "cherry_tomatoes": 2.5, "bibimbap": 3.5, "caesar_salad": 3.5, "greek_salad": 3.0, "olivier_salad": 3.0,
    "salad_fresh": 3.0, "sushi": 2.5, "plov": 2.5, "mashed_potatoes": 2.5, "oatmeal": 2.5, "porridge": 2.5,
    "yogurt": 3.0, "cottage_cheese": 2.5, "watermelon": 3.0, "tofu": 2.5, "beans": 2.0, "guacamole": 2.0,
}

with P.open(encoding="utf-8", newline="") as f:
    rows = list(csv.reader(f))
head = rows[0]
if "thickness_cm" in head:
    col = head.index("thickness_cm")
else:
    head.append("thickness_cm")
    col = len(head) - 1
li, gi = head.index("label"), head.index("group")
for r in rows[1:]:
    t = DISH.get(r[li], GROUP.get(r[gi], 2.0))
    if len(r) <= col:
        r.append("")
    r[col] = f"{t:.1f}"
with P.open("w", encoding="utf-8", newline="") as f:
    csv.writer(f, lineterminator="\n").writerows(rows)
print(f"{len(rows) - 1} classes, thickness_cm set")
