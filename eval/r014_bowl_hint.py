"""R-014 addendum: soup -> bowl container hint. Same raw masks (cache), C3 classifier, Depth Pro cache; E off so the
geometry change is isolated. Run: .venv/Scripts/python.exe eval/r014_bowl_hint.py -> eval/results/r014_bowl_hint*.csv"""
import copy
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from eval.cache import cached_depth, cached_raw_detections, fill_invalid  # noqa: E402
from eval.datasets.ecustfd import PLATE_DIAMETER_CM, load as load_ecust  # noqa: E402
from eval.datasets.fpb import load as load_fpb  # noqa: E402
from eval.datasets.nutrition5k import FOCAL_PX, load as load_n5k  # noqa: E402
from foodest.pipeline import FoodPipeline, PipelineConfig, load_image  # noqa: E402
from foodest.segmentation import GroundedSamSegmenter  # noqa: E402
from foodest.types import Intrinsics  # noqa: E402

cfg = PipelineConfig.from_yaml(ROOT / "ml/configs/default.yaml")
cfg.mass_correction = None
pipe = FoodPipeline(cfg)
pipe.set_mass_correction(None)
GROUPS = ["soup"]


def dets(key, path):
    rgb = load_image(path, cfg.max_side)[0]
    foods, plates = copy.deepcopy(cached_raw_detections(None, key, None))
    foods = GroundedSamSegmenter._dedupe_food(foods, plates)
    pipe.classifier(rgb, foods)
    return rgb, (foods, plates)


jobs = [("FPB", "fpb_" + i.path.stem, i.path, i.weight_g, {}) for i in load_fpb()]
for d in load_n5k():
    jobs.append(("N5K", d.dish_id, d.rgb_path, d.mass_g, {"_n5k": d}))
for i in [x for x in load_ecust() if x.view == "top" and len(x.foods) == 1]:
    k = "ecust_" + i.path.stem
    if (ROOT / "eval/runs/cache/depth_depthpro" / f"{k}.npz").exists():
        jobs.append(("ECUSTFD", k, i.path, i.foods[0]["mass_g"], {}))

rows = []
for ds, key, path, truth, extra in jobs:
    rgb, dt = dets(key, path)
    depth, focal = cached_depth(None, "depthpro", key, None)
    kw = dict(depth=depth, focal_px=focal)
    if "_n5k" in extra:
        d = extra["_n5k"]
        r1 = pipe.analyze(path, detections=copy.deepcopy(dt), depth=fill_invalid(d.depth_m()),
                          intrinsics=Intrinsics(fx=FOCAL_PX, fy=FOCAL_PX, cx=320, cy=240, source="n5k"), scale="metric")
        if r1.scale.get("rim_measured_cm_unscaled"):
            kw["plate_diameter_cm"] = r1.scale["rim_measured_cm_unscaled"]
    if ds == "ECUSTFD" and dt[1]:
        m = max(dt[1], key=lambda p: p.mask.sum()).mask
        rr, gg, _ = rgb[m].mean(0)
        kw["plate_diameter_cm"] = PLATE_DIAMETER_CM["red" if rr > 1.4 * gg else "white"]
    soup = any((pipe.nutrition.get(f.label or "") or type("x", (), {"group": ""})).group in GROUPS for f in dt[0])
    for name, groups in (("без підказки", set()), ("суп -> миска", GROUPS)):
        pipe.cfg.bowl_hint_groups = list(groups)
        r = pipe.analyze(path, detections=copy.deepcopy(dt), **kw)
        rows.append(dict(ds=ds, key=key, variant=name, truth=truth, pred=r.totals["mass_g"], soup=soup,
                         kind=r.scale.get("container_kind"), method=r.scale.get("method")))
pipe.cfg.bowl_hint_groups = []
df = pd.DataFrame(rows)
df.to_csv(ROOT / "eval/results/r014_bowl_hint.csv", index=False)


def m(g):
    e = (g.pred - g.truth) / g.truth * 100
    return pd.Series({"n": len(g), "medAPE_%": e.abs().median(), "MAPE_%": e.abs().mean(), "bias_%": e.median()})


s = pd.concat([df.groupby(["ds", "variant"]).apply(m).assign(subset="усі"),
               df[df.soup].groupby(["ds", "variant"]).apply(m).assign(subset="фото з супом")])
s.to_csv(ROOT / "eval/results/r014_bowl_hint_summary.csv")
print(s.round(1).to_string())
print(df[df.soup & (df.variant == "суп -> миска")][["ds", "key", "truth", "pred", "kind"]].merge(
    df[df.soup & (df.variant == "без підказки")][["key", "pred", "kind"]], on="key", suffixes=("_hint", "_old")).round(0).to_string())
