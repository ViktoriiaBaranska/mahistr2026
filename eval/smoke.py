"""Quick smoke run: python eval/smoke.py IMG [IMG ...] [--plate CM] -> table + artifacts in eval/runs/smoke/"""
import argparse, json, sys
from pathlib import Path

from foodest.pipeline import FoodPipeline, PipelineConfig

ROOT = Path(__file__).resolve().parents[1]

ap = argparse.ArgumentParser()
ap.add_argument("images", nargs="+")
ap.add_argument("--plate", type=float)
ap.add_argument("--out", default=str(ROOT / "eval/runs/smoke"))
a = ap.parse_args()
pipe = FoodPipeline(PipelineConfig.from_yaml(ROOT / "ml/configs/default.yaml"))
out = Path(a.out)
for img in a.images:
    r = pipe.analyze(img, plate_diameter_cm=a.plate, out_dir=out, stem=Path(img).stem)
    d = r.to_dict()
    (out / f"{Path(img).stem}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    sc = d["scale"]
    print(f"\n== {Path(img).name}  scale {sc.get('method')} x{sc.get('factor')} ({sc.get('container_kind')})  "
          f"K {d['intrinsics']['source']}")
    for c in d["plane"].get("containers", []):
        print(f"   [{c['item']}] {c['kind']} ref={c['reference']} tilt {c['reference_plane']['camera_tilt_deg']} "
              f"inl {c['reference_plane']['inlier_ratio']} floor {c['floor_cm']} cm "
              f"rimD {c.get('rim_diameter_cm')} rimH {c.get('rim_height_cm')}")
    for it in d["items"]:
        print(f"   {it['label']:<22} {it['label_conf']:.2f}  V={it['volume_ml']:7.1f} ml  m={it['mass_g']:6.1f} g  "
              f"{it['kcal']:6.1f} kcal  hmax={it['max_height_cm']:.1f} cm")
    for w in d["warnings"]:
        print("   !", w)
    print("   ms:", d["timings_ms"])
