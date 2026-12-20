"""CLI: python -m foodest IMAGE [IMAGE ...] [--plate 26] [--out eval/runs/cli] [--config ml/configs/default.yaml]"""
import argparse
import json
from pathlib import Path

from .pipeline import FoodPipeline, PipelineConfig


def main() -> None:
    ap = argparse.ArgumentParser(prog="foodest")
    ap.add_argument("images", nargs="+")
    ap.add_argument("--plate", type=float, default=None, help="known plate diameter, cm")
    ap.add_argument("--out", default=None, help="directory for artifacts (overlay, depth)")
    ap.add_argument("--config", default=None)
    a = ap.parse_args()
    cfg = PipelineConfig.from_yaml(a.config) if a.config else PipelineConfig()
    pipe = FoodPipeline(cfg)
    for img in a.images:
        res = pipe.analyze(img, plate_diameter_cm=a.plate, out_dir=a.out, stem=Path(img).stem)
        print(json.dumps({"image": img, **res.to_dict()}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
