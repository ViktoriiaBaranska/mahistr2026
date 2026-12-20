"""FPB training crops for classifier C3 (R-013).

Food Portion Benchmark file names look like `<class>_<portion>_<date>_<NN>_...`: one *session*
(`borsh_average_10Dec`) is one physical dish photographed many times. To avoid leakage the split is by session:
  - TEST  = every session that contains one of the 107 R-010 evaluation photos (data/test_photos/fpb) -> never trained on;
  - VAL   = one more session per class (early stopping / model selection);
  - TRAIN = up to `per_class` images from the remaining sessions (round-robin over sessions).
Crops are cut by the YOLO boxes of the label files (class id -> our label via FPB_MAP) and appended to a separate
index `data/classifier/index_c3.csv` (the original R-006 index is not touched).

    python eval/datasets/fpb_train.py --per-class 40
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import random
import re
from collections import defaultdict
from pathlib import Path

from PIL import Image

from eval.datasets.fpb import FPB_MAP, OUT as FPB_TEST, REPO, _names

ROOT = Path(__file__).resolve().parents[2]
HF = ROOT / "data" / "fpb_train" / "_hf"
CROPS = ROOT / "data" / "classifier" / "fpb"
INDEX = ROOT / "data" / "classifier" / "index_c3.csv"
SESSION = re.compile(r"^(?P<cls>.+?)_(?P<portion>small|average|big)_(?P<date>[^_]+)_")


def _cls_of(stem: str) -> str | None:
    return next((c for c in sorted(FPB_MAP, key=len, reverse=True) if stem.startswith(c + "_")), None)


def session_of(stem: str) -> str | None:
    m = SESSION.match(stem)
    return f"{m['cls']}_{m['portion']}_{m['date']}" if m and _cls_of(stem) else None


def test_sessions() -> set[str]:
    """Sessions of the 107 evaluation photos: match their bytes with the originals downloaded by eval/datasets/fpb.py."""
    md5 = lambda p: hashlib.md5(p.read_bytes()).hexdigest()
    ours = {md5(p) for p in (FPB_TEST / "images").glob("*.jpg")}
    out = set()
    for p in (FPB_TEST / "_hf").rglob("images/*.jpg"):
        if md5(p) in ours:
            s = session_of(p.name)
            if s:
                out.add(s)
    return out


def main(per_class: int = 40, val_per_class: int = 10, seed: int = 0) -> None:
    from huggingface_hub import HfApi, snapshot_download
    names = _names()
    files = [s.rfilename for s in HfApi().dataset_info(REPO).siblings]
    imgs = [f for f in files if "/train/images/" in f or "/val/images/" in f]
    by_cls_sess: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for f in imgs:
        s = session_of(f.split("/")[-1])
        if s:
            by_cls_sess[_cls_of(f.split("/")[-1])][s].append(f)
    test = test_sessions()
    print(f"{len(test)} test sessions (contain the R-010 photos) -> excluded from training")
    rng = random.Random(seed)
    pick: list[tuple[str, str]] = []          # (file, split)
    for cls, sess in sorted(by_cls_sess.items()):
        free = [s for s in sorted(sess) if s not in test]
        rng.shuffle(free)
        if len(free) < 2:
            continue
        val_s, train_s = free[0], free[1:]
        pick += [(f, "val") for f in rng.sample(sess[val_s], min(val_per_class, len(sess[val_s])))]
        pools = [rng.sample(sess[s], len(sess[s])) for s in train_s]
        got = 0
        while got < per_class and any(pools):      # round-robin over sessions -> more variety
            for p in pools:
                if p and got < per_class:
                    pick.append((p.pop(), "train")); got += 1
    print(f"downloading {len(pick)} images (+ labels) ...")
    allow = [f for f, _ in pick] + [f.replace("/images/", "/labels/").rsplit(".", 1)[0] + ".txt" for f, _ in pick]
    snapshot_download(REPO, repo_type="dataset", local_dir=HF, allow_patterns=allow, max_workers=8)

    rows = []
    for f, split in pick:
        ip, lp = HF / f, HF / (f.replace("/images/", "/labels/").rsplit(".", 1)[0] + ".txt")
        if not ip.exists() or not lp.exists():
            continue
        im = Image.open(ip).convert("RGB")
        W, H = im.size
        for k, line in enumerate(l.split() for l in lp.read_text().splitlines() if l.strip()):
            name = names[int(line[0])]
            label = FPB_MAP.get(name)
            if label is None:
                continue
            cx, cy, w, h = (float(v) for v in line[1:5])
            pad = 0.12                                  # same context padding as foodest.classification.crop_item
            x1, x2 = (cx - w / 2 - pad * w) * W, (cx + w / 2 + pad * w) * W
            y1, y2 = (cy - h / 2 - pad * h) * H, (cy + h / 2 + pad * h) * H
            box = (max(0, int(x1)), max(0, int(y1)), min(W, int(x2)), min(H, int(y2)))
            if box[2] - box[0] < 32 or box[3] - box[1] < 32:
                continue
            rel = Path(split) / label / f"fpb_{Path(f).stem[:60]}_{k}.jpg"
            dst = CROPS / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            im.crop(box).save(dst, quality=92)
            rows.append(dict(path=f"fpb/{rel.as_posix()}", split=split, label=label, source="fpb",
                             session=session_of(Path(f).name)))
    with open(INDEX, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, ["path", "split", "label", "source", "session"])
        w.writeheader()
        w.writerows(rows)
    n = defaultdict(int)
    for r in rows:
        n[r["split"]] += 1
    print(f"{len(rows)} crops ({dict(n)}), {len({r['label'] for r in rows})} labels -> {INDEX}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=40)
    main(ap.parse_args().per_class)


def load_train_images(max_per_session: int = 2, seed: int = 0) -> list[dict]:
    """Whole FPB images already downloaded by main() (train + val sessions, never the R-010 test sessions), with the
    total weight from the label file (sum over items). For the mass-correction model E (R-015)."""
    names = _names()
    rng = random.Random(seed)
    by_sess = defaultdict(list)
    for split in ("train", "val"):
        for ip in sorted((HF / "FPB_Dataset/RGB" / split / "images").glob("*.jpg")):
            s = session_of(ip.name)
            lp = HF / "FPB_Dataset/RGB" / split / "labels" / (ip.stem + ".txt")
            if not s or not lp.exists():
                continue
            lines = [l.split() for l in lp.read_text().splitlines() if l.strip()]
            if not lines or any(len(l) < 6 or float(l[5]) <= 0 for l in lines):
                continue
            by_sess[s].append(dict(path=ip, session=s, split=split, weight_g=sum(float(l[5]) for l in lines),
                                   n_items=len(lines), fpb_class=names[int(lines[0][0])],
                                   label=FPB_MAP.get(names[int(lines[0][0])])))
    out = []
    for s, v in sorted(by_sess.items()):
        out += rng.sample(v, min(max_per_session, len(v)))
    return out
