"""Food Portion Benchmark (ISSAI, CC BY-NC 4.0) — "like own photos": smartphone / side views, weighed portions,
Central Asian + post-Soviet cuisine (borscht, holubtsi, syrnyky, plov, buckwheat, ...).

https://huggingface.co/datasets/issai/Food_Portion_Benchmark
Labels: YOLO txt with a 6th column = weight in grams. Only train/val labels are public (test is hidden).
We take a small subset of TRAIN+VAL (we never train on FPB; test labels are hidden): single-item images of classes that map to our labels, 3 portions per class.

    python eval/datasets/fpb.py --per-class 3     # -> data/test_photos/fpb/
"""
from __future__ import annotations

import argparse
import csv
import random
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "test_photos" / "fpb"
REPO = "issai/Food_Portion_Benchmark"

# FPB class -> our label (food_classes.csv). Drinks / sauces / unmapped dishes are skipped.
FPB_MAP = {
    "achichuk": "salad_fresh", "almond": "almonds", "beef": "beef", "beef_cutlet": "cutlet", "beet_salad": "beet_salad",
    "bliny": "blini", "borsh": "borscht", "bread": "bread", "broccoli": "broccoli", "buckwheat": "buckwheat",
    "burger": "hamburger", "caesar_salad": "caesar_salad", "cheesecake": "cheesecake", "chicken": "chicken_breast",
    "cottage_cheese": "cottage_cheese", "cupcake": "cup_cakes", "fried_dumplings": "dumplings", "egg": "boiled_egg",
    "fettucini": "pasta", "french_fries": "french_fries", "fresh_salad": "salad_fresh", "golubcy": "holubtsi",
    "greek_salad": "greek_salad", "icecream": "ice_cream", "lulya_kebab": "cutlet", "mashed_potato": "mashed_potatoes",
    "meatball": "cutlet", "olivie_salad": "olivier_salad", "pahlava": "baklava", "pizza": "pizza", "plov": "plov",
    "potato": "boiled_potatoes", "quesadilla": "chicken_quesadilla", "ramen": "ramen", "rice": "white_rice",
    "rice_porridge": "porridge", "salmon": "salmon", "samsa": "samosa", "sausage": "sausage", "spinach": "spinach",
    "syrniki": "syrnyky", "tiramisu": "tiramisu", "vinegret": "vinegret", "walnut": "nuts",
}


@dataclass
class FPBImage:
    path: Path
    fpb_class: str
    label: str
    weight_g: float
    portion: str          # small | average | big


def _names():
    import yaml
    from huggingface_hub import hf_hub_download
    p = hf_hub_download(REPO, "FPB_Dataset/RGB/data.yaml", repo_type="dataset", local_dir=OUT / "_hf")
    n = yaml.safe_load(open(p, encoding="utf-8"))["names"]
    return n if isinstance(n, list) else [n[i] for i in sorted(n)]


def download_subset(per_class: int = 3, seed: int = 0) -> Path:
    from huggingface_hub import HfApi, hf_hub_download
    names = _names()
    files = [s.rfilename for s in HfApi().dataset_info(REPO).siblings]
    # train + val (both have public labels); we never train on FPB, so both are fair test data
    imgs = [f for f in files if "/val/images/" in f or "/train/images/" in f]
    by_class = defaultdict(list)
    for f in imgs:
        stem = f.split("/")[-1]
        cls = next((c for c in sorted(FPB_MAP, key=len, reverse=True) if stem.startswith(c + "_")), None)
        if cls:
            by_class[cls].append(f)
    rng = random.Random(seed)
    rows = []
    for cls, fs in sorted(by_class.items()):
        rng.shuffle(fs)
        got = defaultdict(int)
        for f in fs:
            if sum(got.values()) >= per_class:
                break
            portion = next((p for p in ("small", "average", "big") if f"_{p}_" in f.split("/")[-1]), "na")
            if got[portion] >= 1 and len(got) < 3:   # prefer one image per portion size
                continue
            lbl_path = f.replace("/images/", "/labels/").rsplit(".", 1)[0] + ".txt"
            lp = hf_hub_download(REPO, lbl_path, repo_type="dataset", local_dir=OUT / "_hf")
            lines = [l.split() for l in Path(lp).read_text().splitlines() if l.strip()]
            if len(lines) != 1 or len(lines[0]) < 6:      # single food item with a weight only
                continue
            if names[int(lines[0][0])] != cls:
                continue
            ip = hf_hub_download(REPO, f, repo_type="dataset", local_dir=OUT / "_hf")
            dst = OUT / "images" / f"{cls}_{portion}_{got[portion]}.jpg"
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(Path(ip).read_bytes())
            rows.append(dict(file=dst.name, fpb_class=cls, label=FPB_MAP[cls], weight_g=float(lines[0][5]), portion=portion))
            got[portion] += 1
    idx = OUT / "labels.csv"
    with open(idx, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, ["file", "fpb_class", "label", "weight_g", "portion"])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} images, {len({r['fpb_class'] for r in rows})} classes -> {OUT}")
    return idx


def load() -> list[FPBImage]:
    with open(OUT / "labels.csv", encoding="utf-8") as f:
        return [FPBImage(OUT / "images" / r["file"], r["fpb_class"], r["label"], float(r["weight_g"]), r["portion"])
                for r in csv.DictReader(f) if float(r["weight_g"]) > 0]   # a few labels have weight -1 (missing)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=3)
    download_subset(ap.parse_args().per_class)
