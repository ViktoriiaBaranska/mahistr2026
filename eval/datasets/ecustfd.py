"""ECUSTFD (resized) loader — 2978 photos of 19 food types with a 1-yuan coin (25 mm) as reference,
top (T) and side (S) views, GT volume (water displacement, ml) and mass (g) per food object.

Dataset: https://github.com/Liang-yc/ECUSTFD-resized-  (paper: arXiv:1705.07632)
Download (~130 MB):
    curl -L -o data/ecustfd.zip https://github.com/Liang-yc/ECUSTFD-resized-/archive/refs/heads/master.zip
    unzip data/ecustfd.zip -d data/ecustfd
Plates: white Ø 20.7 cm, red Ø 18.7 cm (both ~2 cm high).
Note: the xls column is labelled "volume(mm^3)" but the values are millilitres (cm^3).
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "data" / "ecustfd" / "ECUSTFD-resized--master"
COIN_DIAMETER_CM = 2.5
PLATE_DIAMETER_CM = {"white": 20.7, "red": 18.7}


@dataclass
class EcustImage:
    path: Path
    view: str                     # "top" | "side"
    foods: list[dict] = field(default_factory=list)   # {id, type, volume_ml, mass_g, bbox}
    coin_bbox: tuple | None = None


def load(root: Path = ROOT) -> list[EcustImage]:
    import pandas as pd
    gt = {}
    for _, df in pd.read_excel(root / "density.xls", sheet_name=None).items():
        for _, r in df.iterrows():
            gt[str(r["id"]).strip()] = (str(r["type"]).strip(), float(r.iloc[2]), float(r.iloc[3]))
    out = []
    for xml in sorted((root / "Annotations").glob("*.xml")):
        tree = ET.parse(xml).getroot()
        fname = tree.findtext("filename")
        m = re.match(r"([a-z_]+?)(\d{3})([TS])", fname)
        if not m:
            continue
        img = EcustImage(path=root / "JPEGImages" / fname, view="top" if m.group(3) == "T" else "side")
        # file name encodes one or two food ids, e.g. "apple001banana002T(1).JPG"
        ids = [a + b for a, b in re.findall(r"([a-z_]+?)(\d{3})", fname.split("(")[0][:-1] if fname[-1] != ")" else fname)]
        for obj in tree.findall("object"):
            name = obj.findtext("name")
            bb = obj.find("bndbox")
            box = tuple(int(float(bb.findtext(k))) for k in ("xmin", "ymin", "xmax", "ymax"))
            if name == "coin":
                img.coin_bbox = box
                continue
            fid = next((i for i in ids if i.startswith(name)), None)
            if fid and fid in gt:
                t, vol, mass = gt[fid]
                img.foods.append(dict(id=fid, type=t, volume_ml=vol, mass_g=mass, bbox=box))
        if img.foods:
            out.append(img)
    return out
