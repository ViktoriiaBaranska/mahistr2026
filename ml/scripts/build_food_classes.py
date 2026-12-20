"""Build ml/src/foodest/nutrition/food_classes.csv — the single class list used by the classifier (variant B)
and by the nutrition stage.

Sources:
  - food101.csv (101 restaurant dishes, our approximate values)
  - Nutrition5k ingredients_metadata.csv (CC BY 4.0) for per-gram kcal/fat/carb/protein of staples
    (download: python eval/datasets/nutrition5k.py, or the file is fetched below if missing)
  - manual values (marked source=approx) for items not in Nutrition5k (mostly Ukrainian dishes)
Densities are approximate bulk densities (g per ml of occupied volume, i.e. including air gaps).

Run:  python ml/scripts/build_food_classes.py
"""
from __future__ import annotations

import csv
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "ml/src/foodest/nutrition/food_classes.csv"
F101 = ROOT / "ml/src/foodest/nutrition/food101.csv"
N5K = ROOT / "data/nutrition5k_subset/ingredients_metadata.csv"
N5K_URL = "https://storage.googleapis.com/nutrition5k_dataset/nutrition5k_dataset/metadata/ingredients_metadata.csv"

# label, prompt (en), name_uk, density g/ml, group, nutrition5k name (None -> manual kcal,P,F,C)
STAPLES = [
    ("white_rice", "boiled white rice", "рис білий варений", 0.80, "grain", "white rice"),
    ("brown_rice", "boiled brown rice", "рис бурий", 0.80, "grain", "brown rice"),
    ("buckwheat", "boiled buckwheat groats", "гречка", 0.75, "grain", None, (110, 4.2, 1.1, 21.3)),
    ("oatmeal", "oatmeal porridge", "вівсянка", 0.95, "grain", "oatmeal"),
    ("quinoa", "cooked quinoa", "кіноа", 0.75, "grain", "quinoa"),
    ("pasta", "plain boiled pasta", "макарони варені", 0.65, "grain", "pasta"),
    ("bread", "slices of bread", "хліб", 0.30, "bread", "bread"),
    ("mashed_potatoes", "mashed potatoes", "картопляне пюре", 1.00, "potato", "mashed potatoes"),
    ("boiled_potatoes", "boiled potatoes", "картопля варена", 0.75, "potato", "potatoes"),
    ("roasted_potatoes", "roasted potato pieces", "картопля запечена", 0.65, "potato", "roasted potatoes"),
    ("sweet_potato", "sweet potato pieces", "батат", 0.70, "potato", "sweet potato"),
    ("chicken_breast", "grilled chicken breast", "куряче філе", 1.00, "meat", "chicken"),
    ("beef", "cooked beef pieces", "яловичина", 1.00, "meat", "beef"),
    ("pork", "cooked pork", "свинина", 1.00, "meat", "pork"),
    ("cutlet", "meat cutlet patty", "котлета", 0.95, "meat", None, (220, 15.0, 15.0, 7.0)),
    ("sausage", "sausages", "ковбаски / сосиски", 0.95, "meat", "sausage"),
    ("bacon", "bacon strips", "бекон", 0.60, "meat", "bacon"),
    ("fish", "cooked white fish fillet", "риба", 1.00, "fish", "fish"),
    ("salmon", "salmon fillet", "лосось", 1.00, "fish", "salmon"),
    ("scrambled_eggs", "scrambled eggs", "яєчня-бовтанка", 0.60, "egg", "scrambled eggs"),
    ("boiled_egg", "boiled egg", "яйце варене", 1.03, "egg", "eggs"),
    ("fried_egg", "fried egg sunny side up", "яєчня-глазунья", 0.90, "egg", "eggs"),
    ("cheese", "pieces of cheese", "сир твердий", 1.05, "dairy", "cheese"),
    ("cottage_cheese", "cottage cheese", "кисломолочний сир", 0.95, "dairy", "cottage cheese"),
    ("yogurt", "yogurt in a bowl", "йогурт", 1.03, "dairy", "yogurt"),
    ("tofu", "tofu cubes", "тофу", 1.00, "protein", "tofu"),
    ("beans", "cooked beans", "квасоля", 0.85, "legume", None, (127, 8.7, 0.5, 22.8)),
    ("broccoli", "broccoli florets", "броколі", 0.35, "veg", "broccoli"),
    ("cauliflower", "cauliflower florets", "цвітна капуста", 0.35, "veg", "cauliflower"),
    ("carrot", "carrot pieces", "морква", 0.60, "veg", "carrot"),
    ("cucumber", "sliced cucumber", "огірок", 0.65, "veg", "cucumbers"),
    ("tomato", "tomato slices", "помідор", 0.70, "veg", "tomatoes"),
    ("cherry_tomatoes", "cherry tomatoes", "помідори чері", 0.60, "veg", "cherry tomatoes"),
    ("bell_pepper", "bell pepper pieces", "болгарський перець", 0.45, "veg", "bell peppers"),
    ("lettuce", "lettuce leaves", "листя салату", 0.15, "veg", "lettuce"),
    ("mixed_greens", "mixed salad greens", "зелений салат мікс", 0.15, "veg", "mixed greens"),
    ("spinach", "spinach leaves", "шпинат", 0.20, "veg", "spinach (raw)"),
    ("cabbage", "shredded cabbage", "капуста", 0.35, "veg", "cabbage"),
    ("green_beans", "green beans", "стручкова квасоля", 0.45, "veg", "green beans"),
    ("corn", "corn kernels", "кукурудза", 0.70, "veg", "corn"),
    ("peas", "green peas", "зелений горошок", 0.70, "veg", "peas"),
    ("mushrooms", "cooked mushrooms", "гриби", 0.55, "veg", "mushroom"),
    ("zucchini", "zucchini slices", "кабачок", 0.60, "veg", "zucchini"),
    ("squash", "roasted squash", "гарбуз", 0.65, "veg", "squash"),
    ("brussels_sprouts", "brussels sprouts", "брюссельська капуста", 0.50, "veg", "brussels sprouts"),
    ("apple", "an apple", "яблуко", 0.80, "fruit", "apple"),
    ("banana", "a banana", "банан", 0.90, "fruit", "banana"),
    ("orange", "an orange", "апельсин", 0.85, "fruit", "orange"),
    ("grapes", "grapes", "виноград", 0.65, "fruit", "grapes"),
    ("strawberries", "strawberries", "полуниця", 0.55, "fruit", "strawberries"),
    ("berries", "mixed berries", "ягоди", 0.60, "fruit", "berries"),
    ("blueberries", "blueberries", "чорниця / лохина", 0.60, "fruit", "blueberries"),
    ("melon", "melon cubes", "диня", 0.60, "fruit", "cantaloupe"),
    ("pineapple", "pineapple chunks", "ананас", 0.60, "fruit", "pineapple"),
    ("watermelon", "watermelon pieces", "кавун", 0.60, "fruit", "watermelon"),
    ("almonds", "almonds", "мигдаль", 0.60, "nuts", "almonds"),
    ("nuts", "mixed nuts", "горіхи", 0.55, "nuts", "nuts"),
    ("avocado", "avocado slices", "авокадо", 0.90, "fruit", "avocado"),
    ("olives", "olives", "оливки", 0.65, "veg", "olives"),
    # Ukrainian dishes (manual approx values per 100 g)
    ("borscht", "borscht, red beet soup in a bowl", "борщ", 1.00, "soup", None, (55, 2.5, 2.5, 6.0)),
    ("varenyky", "varenyky, boiled dumplings", "вареники", 0.90, "dough", None, (200, 5.5, 4.5, 34.0)),
    ("holubtsi", "holubtsi, cabbage rolls", "голубці", 0.95, "stew", None, (120, 7.0, 5.5, 11.0)),
    ("syrnyky", "syrnyky, cottage cheese pancakes", "сирники", 0.85, "dairy", None, (220, 14.0, 9.0, 21.0)),
    ("deruny", "deruny, potato pancakes", "деруни", 0.80, "potato", None, (190, 4.0, 10.0, 22.0)),
    ("olivier_salad", "olivier salad with mayonnaise", "олів'є", 0.85, "salad", None, (190, 5.0, 16.0, 7.0)),
    ("vinegret", "vinegret beet salad", "вінегрет", 0.80, "salad", None, (90, 1.6, 5.0, 9.5)),
    ("blini", "thin pancakes, blini", "млинці", 0.55, "bread", None, (230, 6.0, 9.0, 31.0)),
    ("plov", "plov, rice pilaf with meat", "плов", 0.80, "rice", None, (180, 7.0, 8.0, 21.0)),
    ("chicken_soup", "chicken noodle soup in a bowl", "курячий суп", 1.00, "soup", None, (45, 3.0, 1.5, 4.5)),
    ("salad_fresh", "fresh vegetable salad with tomato and cucumber", "овочевий салат", 0.45, "salad", None, (60, 1.0, 4.5, 4.0)),
    ("porridge", "milk porridge in a bowl", "каша молочна", 0.95, "grain", None, (100, 3.5, 3.0, 15.0)),
]

FIELDS = ["label", "prompt", "name_uk", "kcal_100g", "protein_g", "fat_g", "carbs_g", "density_g_ml", "group", "source"]


def main() -> None:
    if not N5K.exists():
        N5K.parent.mkdir(parents=True, exist_ok=True)
        N5K.write_bytes(urllib.request.urlopen(N5K_URL, timeout=60).read())
    n5k = {}
    with open(N5K, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            n5k[r["ingr"].strip().lower()] = r
    rows = []
    with open(F101, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({**{k: r[k] for k in FIELDS if k in r}, "prompt": r["label"].replace("_", " "),
                         "source": "food101_approx"})
    missing = []
    for item in STAPLES:
        label, prompt, uk, dens, group, n5_name = item[:6]
        if n5_name and n5_name in n5k:
            r = n5k[n5_name]
            kcal, p, fat, c = (float(r["cal/g"]) * 100, float(r["protein(g)"]) * 100,
                               float(r["fat(g)"]) * 100, float(r["carb(g)"]) * 100)
            src = f"nutrition5k:{n5_name}"
        elif len(item) > 6:
            kcal, p, fat, c = item[6]
            src = "approx"
        else:
            missing.append(n5_name)
            continue
        rows.append(dict(label=label, prompt=prompt, name_uk=uk, kcal_100g=round(kcal, 1), protein_g=round(p, 2),
                         fat_g=round(fat, 2), carbs_g=round(c, 2), density_g_ml=dens, group=group, source=src))
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} classes -> {OUT}")
    import runpy                                   # thickness prior column (R-012)
    runpy.run_path(str(Path(__file__).with_name("add_thickness_prior.py")), run_name="__main__")
    if missing:
        print("NOT FOUND in Nutrition5k (skipped):", missing)


if __name__ == "__main__":
    main()
