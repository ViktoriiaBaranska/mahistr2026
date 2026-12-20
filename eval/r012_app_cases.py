"""R-012: the two failing photos from the manual app test, full pipeline (models loaded), guard off vs default config.
Run: .venv/Scripts/python.exe eval/r012_app_cases.py  -> eval/results/r012_app_cases.csv
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from foodest.pipeline import FoodPipeline, PipelineConfig  # noqa: E402

CASES = [  # (name, path, ground truth g)
    ("carrot+cauliflower+melon (app)", ROOT / "data/uploads/analyses/5/2169f9e7-318f-4114-b985-d78f53ae1cdc/image.jpg", 215.0),
    ("FPB pizza_average_0", ROOT / "data/test_photos/fpb/images/pizza_average_0.jpg", 123.0),
]
cfg = PipelineConfig.from_yaml(ROOT / "ml/configs/default.yaml")
pipe = FoodPipeline(cfg)
rows = []
for name, path, gt in CASES:
    if not path.exists():
        print("missing", path)
        continue
    for policy in ("off", cfg.relief_fallback):
        pipe.cfg.relief_fallback = policy
        r = pipe.analyze(path)
        rows.append(dict(case=name, policy=f"{policy} r={cfg.relief_ratio}" if policy != "off" else "off", gt_g=gt,
                         pred_g=round(r.totals["mass_g"], 1),
                         items="; ".join(f"{i.label} {i.mass_g:.0f} g ({i.volume_source}, h̄={i.mean_height_cm:.2f} cm, "
                                         f"A={i.area_cm2:.0f} cm², t={i.thickness_prior_cm})" for i in r.items)))
df = pd.DataFrame(rows)
df.to_csv(ROOT / "eval/results/r012_app_cases.csv", index=False)
print(df.to_string())
