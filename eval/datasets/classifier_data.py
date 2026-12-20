"""Training data for our own food classifier (variant C).

Sources (downloaded to data/hf/ by snapshot_download, see notebooks/05_classifier_dataset.ipynb):
  - Food-101 (ethz/food101): 101 dishes, 750 train / 250 test images each
  - FoodSeg103 (EduardoPacheco/FoodSeg103, Apache-2.0): 7k images with per-pixel ingredient masks ->
    we CROP single ingredients (rice, broccoli, egg, ...) and map them to our staple classes

Output: data/classifier/{train,val,test}/<label>/<id>.jpg (short side 256 px) + data/classifier/index.csv
Labels are the `label` column of ml/src/foodest/nutrition/food_classes.csv.
"""
from __future__ import annotations

import csv
import io
import random
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
HF = ROOT / "data" / "hf"
OUT = ROOT / "data" / "classifier"

# FoodSeg103 category name -> our label (None = not used). Ingredients that Food-101 does not cover.
FOODSEG_MAP = {
    "egg": "boiled_egg", "almond": "almonds", "cashew": "nuts", "walnut": "nuts", "peanut": "nuts",
    "apple": "apple", "banana": "banana", "strawberry": "strawberries", "blueberry": "blueberries",
    "raspberry": "berries", "cherry": "berries", "grape": "grapes", "melon": "melon", "orange": "orange",
    "pineapple": "pineapple", "watermelon": "watermelon", "avocado": "avocado", "olives": "olives",
    "pork": "pork", "chicken duck": "chicken_breast", "sausage": "sausage", "fish": "fish",
    "bread": "bread", "corn": "corn", "pasta": "pasta", "rice": "white_rice", "tofu": "tofu",
    "potato": "boiled_potatoes", "cauliflower": "cauliflower", "tomato": "tomato", "lettuce": "lettuce",
    "pumpkin": "squash", "cucumber": "cucumber", "carrot": "carrot", "broccoli": "broccoli",
    "cabbage": "cabbage", "green beans": "green_beans", "French beans": "green_beans", "pepper": "bell_pepper",
    "king oyster mushroom": "mushrooms", "shiitake": "mushrooms", "enoki mushroom": "mushrooms",
    "oyster mushroom": "mushrooms", "white button mushroom": "mushrooms", "salad": "mixed_greens",
    "red beans": "beans", "soy": "beans", "cheese butter": "cheese", "steak": "steak",
    "french fries": "french_fries", "ice cream": "ice_cream", "pizza": "pizza", "hamburg": "hamburger",
    "wonton dumplings": "dumplings",
}


def our_labels() -> list[str]:
    with open(ROOT / "ml/src/foodest/nutrition/food_classes.csv", encoding="utf-8") as f:
        return [r["label"] for r in csv.DictReader(f)]


def _img(cell) -> Image.Image:
    if isinstance(cell, dict):
        cell = cell.get("bytes")
    return Image.open(io.BytesIO(cell))


def _save(img: Image.Image, path: Path, short: int = 256) -> None:
    img = img.convert("RGB")
    s = short / min(img.size)
    if s < 1:
        img = img.resize((max(1, round(img.width * s)), max(1, round(img.height * s))), Image.BILINEAR)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "JPEG", quality=90)


def foodseg_categories() -> list[str]:
    """Category names from the dataset README (id order)."""
    txt = (HF / "FoodSeg103" / "README.md").read_text(encoding="utf-8")
    import re
    names = {int(m.group(1)): m.group(2).strip()          # markdown table rows "| id | name |"
             for m in re.finditer(r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|", txt, re.M)}
    return [names[i] for i in sorted(names)]


def foodseg_crops(max_per_class: int = 600, min_area: float = 0.02, pad: float = 0.1, seed: int = 0):
    """Yield (split, label, PIL crop) from FoodSeg103: one crop per (image, ingredient) bounding box."""
    import pyarrow.parquet as pq
    from scipy import ndimage
    cats = foodseg_categories()
    rng = random.Random(seed)
    count = Counter()
    for f in sorted((HF / "FoodSeg103" / "data").glob("*.parquet")):
        split = "train" if "train" in f.name else "test"
        table = pq.read_table(f)
        cols = table.column_names
        for row in table.to_pylist():
            img = _img(row["image"]).convert("RGB")
            mask = np.asarray(_img(row["label"]))
            if mask.ndim == 3:
                mask = mask[..., 0]
            h, w = mask.shape
            for cid in np.unique(mask):
                if cid == 0 or cid >= len(cats):
                    continue
                label = FOODSEG_MAP.get(cats[cid])
                if label is None or count[(split, label)] >= (max_per_class if split == "train" else max_per_class // 3):
                    continue
                m = mask == cid
                lab, n = ndimage.label(m)
                if n == 0:
                    continue
                sizes = ndimage.sum(m, lab, range(1, n + 1))
                k = int(np.argmax(sizes)) + 1
                if sizes[k - 1] < min_area * h * w:
                    continue
                ys, xs = np.nonzero(lab == k)
                x1, x2, y1, y2 = xs.min(), xs.max(), ys.min(), ys.max()
                px, py = int((x2 - x1) * pad), int((y2 - y1) * pad)
                box = (max(0, x1 - px), max(0, y1 - py), min(w, x2 + px + 1), min(h, y2 + py + 1))
                sx, sy = img.width / w, img.height / h
                crop = img.crop((int(box[0] * sx), int(box[1] * sy), int(box[2] * sx), int(box[3] * sy)))
                count[(split, label)] += 1
                yield split, label, crop
        del table


def food101(per_class_train: int = 300, per_class_test: int = 100, seed: int = 0):
    """Yield (split, label, PIL image) from Food-101 (subsampled for a 6 GB laptop GPU)."""
    import pyarrow.parquet as pq
    names = None
    readme = (HF / "food101" / "README.md").read_text(encoding="utf-8")
    import re
    found = re.findall(r"^\s*'?(\d+)'?\s*:\s*([a-z_]+)\s*$", readme, re.M)
    if found:
        names = [n for _, n in sorted(found, key=lambda x: int(x[0]))]
    rng = random.Random(seed)
    for split, cap in (("train", per_class_train), ("validation", per_class_test)):
        files = sorted((HF / "food101" / "data").glob(f"{split}-*.parquet"))
        by_class = defaultdict(list)
        for f in files:
            t = pq.read_table(f, columns=["label"])
            for i, lab in enumerate(t.column("label").to_pylist()):
                by_class[lab].append((f, i))
        chosen = defaultdict(set)
        for lab, items in by_class.items():
            for f, i in rng.sample(items, min(cap, len(items))):
                chosen[f].add(i)
        for f in files:
            if not chosen[f]:
                continue
            t = pq.read_table(f)
            imgs, labs = t.column("image").to_pylist(), t.column("label").to_pylist()
            for i in sorted(chosen[f]):
                yield ("train" if split == "train" else "test"), names[labs[i]], _img(imgs[i])
            del t


def build(val_frac: float = 0.1, seed: int = 0, **kw) -> Path:
    """Write the image folders + index.csv. Returns the index path."""
    labels = set(our_labels())
    rng = random.Random(seed)
    rows, n = [], Counter()
    for source, gen in (("food101", food101(**{k: v for k, v in kw.items() if k.startswith("per_class")})),
                        ("foodseg103", foodseg_crops(**{k: v for k, v in kw.items() if k in ("max_per_class",)}))):
        for split, label, img in gen:
            if label not in labels:
                continue
            if split == "train" and rng.random() < val_frac:
                split = "val"
            n[label] += 1
            p = OUT / split / label / f"{source}_{n[label]:05d}.jpg"
            _save(img, p)
            rows.append(dict(path=str(p.relative_to(OUT)).replace("\\", "/"), split=split, label=label, source=source))
    idx = OUT / "index.csv"
    with open(idx, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["path", "split", "label", "source"])
        w.writeheader()
        w.writerows(rows)
    return idx
