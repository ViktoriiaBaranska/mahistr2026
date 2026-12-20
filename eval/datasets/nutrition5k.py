"""Nutrition5k (Google, CVPR 2021) — download a small overhead RGB-D subset + loader.

Dataset: https://github.com/google-research-datasets/Nutrition5k  (CC BY 4.0)
Each dish: overhead RealSense RGB (640x480) + raw depth (uint16, 1e-4 m units) + weighed mass/kcal/macros.

Usage:
    python eval/datasets/nutrition5k.py --n 60            # -> data/nutrition5k_subset/
"""
from __future__ import annotations

import argparse
import csv
import io
import random
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np

BASE = "https://storage.googleapis.com/nutrition5k_dataset/nutrition5k_dataset"
ROOT = Path(__file__).resolve().parents[2] / "data" / "nutrition5k_subset"

# Overhead camera: 35.9 cm above the capture plane, per-pixel area 5.957e-3 cm^2 at that distance (paper, sec. 3)
CAMERA_HEIGHT_M = 0.359
PIXEL_AREA_CM2 = 5.957e-3
FOCAL_PX = CAMERA_HEIGHT_M * 100 / np.sqrt(PIXEL_AREA_CM2)   # ~465 px for 640x480
DEPTH_UNIT_M = 1e-4


@dataclass
class Dish:
    dish_id: str
    mass_g: float
    kcal: float
    fat_g: float
    carbs_g: float
    protein_g: float
    ingredients: list[tuple[str, float]]   # (name, grams)
    rgb_path: Path
    depth_path: Path

    def depth_m(self) -> np.ndarray:
        from PIL import Image
        return np.asarray(Image.open(self.depth_path)).astype(np.float32) * DEPTH_UNIT_M


def _get(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def parse_metadata(text: str) -> dict[str, dict]:
    out = {}
    for row in csv.reader(io.StringIO(text)):
        if not row or not row[0].startswith("dish_"):
            continue
        ings = []
        for i in range(6, len(row) - 6, 7):  # id, name, grams, kcal, fat, carb, protein
            try:
                ings.append((row[i + 1], float(row[i + 2])))
            except (ValueError, IndexError):
                break
        out[row[0]] = dict(kcal=float(row[1]), mass_g=float(row[2]), fat_g=float(row[3]),
                           carbs_g=float(row[4]), protein_g=float(row[5]), ingredients=ings)
    return out


def download(n: int, seed: int = 0, min_mass: float = 50.0) -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    meta_txt = ""
    for cafe in ("cafe1", "cafe2"):
        p = ROOT / f"dish_metadata_{cafe}.csv"
        if not p.exists():
            p.write_bytes(_get(f"{BASE}/metadata/dish_metadata_{cafe}.csv"))
        meta_txt += p.read_text(encoding="utf-8")
    meta = parse_metadata(meta_txt)
    ids_p = ROOT / "depth_test_ids.txt"
    if not ids_p.exists():
        ids_p.write_bytes(_get(f"{BASE}/dish_ids/splits/depth_test_ids.txt"))
    ids = [i.strip() for i in ids_p.read_text().split() if i.strip() in meta and meta[i.strip()]["mass_g"] >= min_mass]
    random.Random(seed).shuffle(ids)
    got = 0
    for did in ids:
        d = ROOT / did
        if (d / "rgb.png").exists() and (d / "depth_raw.png").exists():
            got += 1
        else:
            try:
                d.mkdir(exist_ok=True)
                for f in ("rgb.png", "depth_raw.png"):
                    (d / f).write_bytes(_get(f"{BASE}/imagery/realsense_overhead/{did}/{f}"))
                got += 1
            except Exception as e:  # some dishes lack overhead imagery
                print("skip", did, e)
                for f in d.glob("*"):
                    f.unlink()
                d.rmdir()
        if got >= n:
            break
    print(f"{got} dishes in {ROOT}")


def load(root: Path = ROOT) -> list[Dish]:
    meta = {}
    for p in root.glob("dish_metadata_*.csv"):
        meta |= parse_metadata(p.read_text(encoding="utf-8"))
    dishes = []
    for d in sorted(root.glob("dish_*")):
        if d.is_dir() and d.name in meta and (d / "rgb.png").exists():
            m = meta[d.name]
            dishes.append(Dish(d.name, m["mass_g"], m["kcal"], m["fat_g"], m["carbs_g"], m["protein_g"],
                               m["ingredients"], d / "rgb.png", d / "depth_raw.png"))
    return dishes


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    download(a.n, a.seed)
