"""End-to-end pipeline: photo -> items with class, volume, mass, kcal, macros.

Status: own
    M1 segmentation (food + plate) -> M1 classification -> M2 metric depth -> M4 plane -> M3 scale -> M5 volume -> M6 nutrition
"""
from __future__ import annotations

import copy
import io
import os
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

import numpy as np
import yaml
from PIL import Image, ImageOps

from . import __version__
from .depth import DepthModel, exif_f35, intrinsics_from_f35, DEFAULT_F35_MM
from .geometry import backproject, sor_filter, align_to_plane, build_container, fit_table_plane
from .nutrition import NutritionTable
from .scale import decide_scale
from .types import AnalysisResult, ItemResult, Detection, Intrinsics
from .volume import METHODS, footprint_area, relief_volume


@dataclass
class PipelineConfig:
    max_side: int = 1024
    device: str | None = None
    models_dir: str | None = None
    depth_model: str = "depthpro"   # depthpro | small | base | large | HF name
    detector: str = "IDEA-Research/grounding-dino-tiny"
    sam: str = "sam2.1_t.pt"
    prompt: str = "food. plate. bowl."
    box_threshold: float = 0.30
    classifier: str = "zeroshot:google/siglip2-base-patch16-224"  # zeroshot:<model> | <HF image-classification model>
    classifier_head: str | None = None   # trained linear head (relative to models_dir) -> hybrid classifier
    classifier_tau: float = 0.35
    volume_method: str = "elevation_grid"
    cell_mm: float = 2.0
    # relief check (R-012): mean height = volume / footprint area is compared with the class thickness prior t.
    #   off     - always use the measured relief
    #   replace - if mean height < relief_ratio * t: volume = area * t
    #   floor   - volume = max(measured, relief_ratio * area * t)
    relief_fallback: str = "off"
    relief_ratio: float = 0.5
    bowl_hint_groups: list = field(default_factory=list)   # food groups that force a bowl container, e.g. ["soup"];
                                                           # off by default: R-014 addendum (15 cm bowl prior too small)
    mass_correction: str | None = None   # variant E (R-015): JSON model relative to models_dir; None = off
    ring_inner: float = 0.02   # fraction of image diagonal
    ring_outer: float = 0.10
    plane_threshold_rel: float = 0.01  # RANSAC threshold relative to median depth
    min_plane_points: int = 300
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_yaml(cls, path: str | os.PathLike) -> "PipelineConfig":
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        md = known.get("models_dir")
        if md and not os.path.isabs(md):
            known["models_dir"] = str((Path(path).parent / md).resolve())
        cfg = cls(**known)
        cfg.extra = {k: v for k, v in data.items() if k not in cls.__dataclass_fields__}
        return cfg


def load_image(src: str | os.PathLike | bytes | Image.Image, max_side: int) -> tuple[np.ndarray, Image.Image]:
    if isinstance(src, Image.Image):
        img = src
    elif isinstance(src, (bytes, bytearray)):
        img = Image.open(io.BytesIO(src))
    else:
        img = Image.open(src)
    exif_img = img
    img = ImageOps.exif_transpose(img).convert("RGB")
    s = max_side / max(img.size)
    if s < 1:
        img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    return np.asarray(img), exif_img


class FoodPipeline:
    def __init__(self, cfg: PipelineConfig | None = None, load: bool = True):
        self.cfg = cfg or PipelineConfig()
        self.nutrition = NutritionTable()
        self.depth = self.segmenter = self.classifier = None
        self.mass_corr = None
        self.set_mass_correction(self.cfg.mass_correction)
        if load:
            self.load()

    def set_mass_correction(self, path: str | None) -> None:
        """Enable / disable variant E (tiny JSON model, loaded even without the neural models)."""
        from .mass_correction import MassCorrection
        self.cfg.mass_correction = path
        full = os.path.join(self.cfg.models_dir or "", path) if path else None
        self.mass_corr = MassCorrection(full) if full and os.path.exists(full) else None

    def load(self) -> None:
        from .classification import HFFoodClassifier, ZeroShotFoodClassifier
        from .segmentation import GroundedSamSegmenter
        c = self.cfg
        self.depth = DepthModel(c.depth_model, device=c.device)
        self.segmenter = GroundedSamSegmenter(dino=c.detector, sam=c.sam, prompt=c.prompt,
                                              box_threshold=c.box_threshold, device=c.device, models_dir=c.models_dir)
        if c.classifier.startswith("zeroshot:"):
            head = None
            if c.classifier_head:
                head = os.path.join(c.models_dir or "", c.classifier_head)
                if not os.path.exists(head):
                    head = None   # not trained yet -> pure zero-shot
            self.classifier = ZeroShotFoodClassifier(c.classifier.split(":", 1)[1], device=c.device,
                                                     head_path=head, tau=c.classifier_tau)
        else:
            self.classifier = HFFoodClassifier(c.classifier, device=c.device)

    @property
    def version(self) -> str:
        c = self.cfg
        cls = getattr(self.classifier, "name", c.classifier) if self.classifier else c.classifier
        relief = "" if c.relief_fallback == "off" else f"|relief:{c.relief_fallback}{c.relief_ratio:g}"
        e = f"|E:{self.mass_corr.name}" if getattr(self, "mass_corr", None) else ""
        return f"foodest-{__version__}|{c.depth_model}|gdino+sam2|{cls}|{c.volume_method}{relief}{e}"

    # ------------------------------------------------------------------------------------------
    def analyze(self, image, plate_diameter_cm: float | None = None, out_dir: str | os.PathLike | None = None,
                stem: str = "analysis", *, detections: tuple | None = None, depth: np.ndarray | None = None,
                focal_px: float | None = None, intrinsics: Intrinsics | None = None,
                scale: float | str | None = None) -> AnalysisResult:
        """Run the pipeline on one image.

        Research hooks (used by notebooks / eval; the API uses defaults):
          detections  (foods, plates) from a previous run -> skip segmentation + classification
          depth       metric depth map (e.g. ground truth or cached) -> skip the depth model
          focal_px / intrinsics  override camera intrinsics
          scale       None = automatic policy (scale.decide_scale) | "metric" = trust the depth as is |
                      float = fixed factor | "distance:<m>" = median non-food depth equals <m> (known camera height)
        """
        c = self.cfg
        t: dict[str, float] = {}
        warnings: list[str] = []
        tic = time.perf_counter

        t0 = tic()
        rgb, exif_img = load_image(image, c.max_side)
        h, w = rgb.shape[:2]
        t["load"] = (tic() - t0) * 1e3

        if detections is None:
            t0 = tic(); foods, plates = self.segmenter.predict(rgb); t["segmentation"] = (tic() - t0) * 1e3
            t0 = tic(); self.classifier(rgb, foods); t["classification"] = (tic() - t0) * 1e3
        else:
            foods, plates = copy.deepcopy(detections[0]), copy.deepcopy(detections[1])
        self._detections = (copy.deepcopy(foods), copy.deepcopy(plates))
        if depth is None:
            t0 = tic(); depth, focal = self.depth.predict(rgb); t["depth"] = (tic() - t0) * 1e3
        else:
            focal = None
        focal = focal_px or focal
        f35 = exif_f35(exif_img)
        if intrinsics is not None:
            K = intrinsics
        elif focal_px:
            K = intrinsics_from_f35(focal * 43.27 / np.hypot(w, h), (w, h), "given")
        elif f35:
            K = intrinsics_from_f35(f35, (w, h), "exif")
        elif focal:
            K = intrinsics_from_f35(focal * 43.27 / np.hypot(w, h), (w, h), "model")
        else:
            K = intrinsics_from_f35(DEFAULT_F35_MM, (w, h), "default_f35")

        t0 = tic()
        cloud = backproject(depth, K)
        result = AnalysisResult(items=[], scale={}, plane={}, intrinsics=asdict(K), timings_ms=t,
                                pipeline_version=self.version, warnings=warnings)
        if not foods:
            warnings.append("no food detected")
            t["geometry"] = (tic() - t0) * 1e3
            self._save_artifacts(result, rgb, depth, foods, plates, out_dir, stem)
            return result

        diag = float(np.hypot(w, h))
        food_union = np.logical_or.reduce([f.mask for f in foods])
        all_dets = food_union.copy()
        for p in plates:
            all_dets |= p.mask
        med_depth = float(np.median(depth[food_union]))

        # assign every food item to a container (plate/bowl) whose box covers most of it
        owner = [self._owner(f, plates) for f in foods]
        full = {i: p.mask | (food_union & self._bbox_mask(p.bbox, food_union.shape)) for i, p in enumerate(plates)}

        # ---- 1. global metric scale from the main container --------------------------------
        used = [o for o in owner if o is not None]
        main = max(set(used), key=lambda i: sum(f.mask.sum() for f, o in zip(foods, owner) if o == i)) if used else None
        rim_d, kind = None, None
        if main is not None:
            table0 = fit_table_plane(cloud, full[main], all_dets, diag, med_depth)
            if table0 is not None:
                main_foods = [f for f, o in zip(foods, owner) if o == main]
                dom = max(main_foods, key=lambda f: f.mask.sum()) if main_foods else None
                c0 = build_container(full[main], food_union, np.zeros_like(food_union), cloud, table0, diag, med_depth,
                                     kind_hint=self._kind_hint(dom.label if dom else None))
                rim_d, kind = c0.diameter, c0.kind
        if scale is None:
            s, scale_info, w_scale = decide_scale(rim_d, kind, plate_diameter_cm, med_depth)
        else:
            s, w_scale = 1.0, []
            if scale == "metric":
                method = "metric_depth"
            elif isinstance(scale, str) and scale.startswith("distance:"):
                s, method = float(scale.split(":")[1]) / float(np.median(depth[~all_dets])), "known_distance"
            else:
                s, method = float(scale), "fixed"
            scale_info = {"method": method, "factor": round(s, 4), "container_kind": kind,
                          "rim_measured_cm_unscaled": round(rim_d * 100, 1) if rim_d else None}
        warnings += w_scale
        cloud *= s
        result.scale = scale_info

        # ---- 2. per item: table plane, container model, volume ----------------------------
        vol_fn = METHODS[c.volume_method]
        tables: dict = {}
        containers_info = []
        conts: list = []
        for f, o in zip(foods, owner):
            region = full[o] if o is not None else f.mask
            key = o if o is not None else ("item", id(f))
            if key not in tables:
                tables[key] = fit_table_plane(cloud, region, all_dets, diag, med_depth * s)
            table = tables[key]
            if table is None:
                warnings.append(f"{f.label}: no table plane found, skipped")
                continue
            if table.inlier_ratio < 0.5:
                warnings.append(f"{f.label}: table plane unreliable (inliers {table.inlier_ratio:.0%})")
            others = food_union & ~f.mask
            cont = build_container(full[o] if o is not None else None, f.mask, others, cloud, table, diag, med_depth * s,
                                   kind_hint=self._kind_hint(f.label))
            containers_info.append({"item": f.label, **cont.to_dict()})
            conts.append((f, cont))

            pts = cloud[f.mask]
            pts = pts[sor_filter(pts)]
            aligned = align_to_plane(pts, cont.reference)
            aligned[:, 2] -= cont.base(aligned[:, :2])
            kw = {"cell_mm": c.cell_mm} if c.volume_method == "elevation_grid" else {}
            vol_m3, hmax = vol_fn(aligned, **kw)
            vol_ml, hmax_cm = vol_m3 * 1e6, hmax * 100
            area_cm2 = footprint_area(aligned, c.cell_mm) * 1e4
            mean_h = vol_ml / area_cm2 if area_cm2 > 0 else 0.0
            t_prior = self.nutrition.thickness_cm(f.label or "")
            measured_ml = vol_ml
            vol_ml, source = relief_volume(vol_ml, area_cm2, t_prior, c.relief_fallback, c.relief_ratio)
            if source == "prior":
                warnings.append(f"{f.label}: relief too flat ({mean_h:.1f} cm mean height), volume from typical "
                                f"thickness {t_prior:.1f} cm - estimate is approximate")
            nut = self.nutrition.compute(f.label or "", vol_ml)
            if hmax_cm > 15:
                warnings.append(f"{f.label}: max height {hmax_cm:.0f} cm looks implausible")
            result.items.append(ItemResult(
                label=f.label or "unknown", label_conf=f.label_conf or 0.0, top_k=f.top_k, bbox=f.bbox,
                area_px=int(f.mask.sum()), volume_ml=vol_ml, density_g_ml=nut["density_g_ml"], mass_g=nut["mass_g"],
                kcal=nut["kcal"], protein_g=nut["protein_g"], fat_g=nut["fat_g"], carbs_g=nut["carbs_g"],
                volume_method=f"{c.volume_method}+{cont.kind}", max_height_cm=hmax_cm,
                nutrition_matched=nut["nutrition_matched"], area_cm2=area_cm2, mean_height_cm=mean_h,
                thickness_prior_cm=t_prior, volume_measured_ml=measured_ml, volume_source=source))
        result.plane = {"containers": containers_info}
        # E is trained on photos without a known plate diameter (FPB); with a given diameter it hurts (R-015)
        if self.mass_corr is not None and result.items and result.scale.get("method") in ("plate_assumed", "distance_prior"):
            from .mass_correction import features
            plate_px = max((int(p.mask.sum()) for p in plates), default=0)
            self.mass_corr.apply(result, features(result, int(food_union.sum()), plate_px, food_union.size))
        self._debug = {"depth": depth, "K": K, "cloud": cloud, "foods": foods, "plates": plates, "tables": tables, "owner": owner, "full": full, "rgb": rgb,
                       "containers": conts, "scale": s}
        t["geometry"] = (tic() - t0) * 1e3
        self._save_artifacts(result, rgb, depth, foods, plates, out_dir, stem)
        if out_dir is not None and conts:
            from .export import export_cloud
            n = export_cloud(Path(out_dir) / f"{stem}_cloud.bin", cloud, rgb, foods, plates, conts)
            if n:
                result.artifacts["cloud"] = f"{stem}_cloud.bin"
        return result

    # ------------------------------------------------------------------------------------------
    def _kind_hint(self, label: str | None) -> str | None:
        """Soups are served in bowls (R-014: a full bowl seen from the side looks like a plate). Off unless
        `bowl_hint_groups` is set: with the 15 cm bowl prior big soup portions get underestimated."""
        row = self.nutrition.get(label or "")
        return "bowl" if row is not None and row.group in set(self.cfg.bowl_hint_groups or []) else None

    @staticmethod
    def _bbox_mask(b, shape):
        m = np.zeros(shape, bool)
        m[b[1]:b[3], b[0]:b[2]] = True
        return m

    @staticmethod
    def _owner(food: Detection, plates: list[Detection]) -> int | None:
        """The container the food lies in: among containers whose box covers >50 % of the item, the SMALLEST one.

        A plate on a tray / a bowl on a plate: both boxes cover the food; the old rule (first / max coverage) often
        picked the tray, whose ~45 cm rim was then scaled to a 25 cm "plate" -> mass x0.1-0.3 (R-010, notebook 09).
        """
        best, best_area = None, None
        n = max(1, food.mask.sum())
        for i, p in enumerate(plates):
            cov = (FoodPipeline._bbox_mask(p.bbox, food.mask.shape) & food.mask).sum() / n
            area = (p.bbox[2] - p.bbox[0]) * (p.bbox[3] - p.bbox[1])
            if cov > 0.5 and (best_area is None or area < best_area):
                best, best_area = i, area
        return best

    @staticmethod
    def _save_artifacts(result, rgb, depth, foods, plates, out_dir, stem):
        if out_dir is None:
            return
        import cv2
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        overlay = rgb.copy()
        rng = np.random.default_rng(1)
        for p in plates:
            overlay[p.mask] = (0.75 * overlay[p.mask] + 0.25 * np.array([80, 80, 255])).astype(np.uint8)
        for f, item in zip(foods, result.items or [None] * len(foods)):
            col = rng.integers(60, 255, 3)
            overlay[f.mask] = (0.45 * overlay[f.mask] + 0.55 * col).astype(np.uint8)
            x1, y1 = f.bbox[0], f.bbox[1]
            txt = f"{f.label} {item.mass_g:.0f}g {item.kcal:.0f}kcal" if item else str(f.label)
            cv2.putText(overlay, txt, (x1 + 4, max(18, y1 + 18)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3)
            cv2.putText(overlay, txt, (x1 + 4, max(18, y1 + 18)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
        cv2.imwrite(str(out / f"{stem}_overlay.jpg"), overlay[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90])
        d = depth.copy()
        lo, hi = np.percentile(d, [2, 98])
        d8 = (np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1) * 255).astype(np.uint8)
        cv2.imwrite(str(out / f"{stem}_depth.png"), cv2.applyColorMap(255 - d8, cv2.COLORMAP_TURBO))
        np.save(out / f"{stem}_depth.npy", depth.astype(np.float16))
        result.artifacts = {"overlay": f"{stem}_overlay.jpg", "depth": f"{stem}_depth.png",
                            "depth_npy": f"{stem}_depth.npy"}
