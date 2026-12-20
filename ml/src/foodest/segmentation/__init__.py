"""M1a Food & plate segmentation without food-specific training.

Status: as-is (models) + own (prompting, filtering, mask post-processing)
Models:
  - Grounding DINO (open-vocabulary detector), IDEA-Research/grounding-dino-tiny, Apache-2.0 — boxes for "food", "plate", "bowl"
  - SAM 2.1 (Segment Anything 2), Meta, Apache-2.0, via ultralytics (AGPL-3.0) — box-prompted masks

Replaceable later by a single YOLO11-seg trained once on a food segmentation dataset (same interface).
"""
from __future__ import annotations

import numpy as np

from ..types import Detection

PLATE_WORDS = ("plate", "bowl", "dish")


def _box_iou(a, b) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def _nms(boxes, scores, iou_thr):
    order = np.argsort(scores)[::-1]
    keep = []
    for i in order:
        if all(_box_iou(boxes[i], boxes[j]) < iou_thr for j in keep):
            keep.append(i)
    return keep


class GroundedSamSegmenter:
    def __init__(self, dino: str = "IDEA-Research/grounding-dino-tiny", sam: str = "sam2.1_t.pt",
                 prompt: str = "food. plate. bowl.", box_threshold: float = 0.30, text_threshold: float = 0.25,
                 device: str | None = None, models_dir: str | None = None):
        import torch
        from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
        from ultralytics import SAM

        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.processor = AutoProcessor.from_pretrained(dino)
        self.dino = AutoModelForZeroShotObjectDetection.from_pretrained(dino).to(self.device).eval()
        sam_path = sam
        if models_dir:
            import os
            cand = os.path.join(models_dir, sam)
            sam_path = cand if os.path.exists(cand) else sam
        self.sam = SAM(sam_path)
        self.prompt, self.box_thr, self.text_thr = prompt, box_threshold, text_threshold

    # ---- detection -------------------------------------------------------------------------
    def _detect(self, rgb: np.ndarray):
        from PIL import Image
        torch = self.torch
        h, w = rgb.shape[:2]
        inputs = self.processor(images=Image.fromarray(rgb), text=self.prompt, return_tensors="pt").to(self.device)
        with torch.inference_mode():
            out = self.dino(**inputs)
        kw = dict(target_sizes=[(h, w)], text_threshold=self.text_thr)
        try:
            res = self.processor.post_process_grounded_object_detection(out, inputs.input_ids, threshold=self.box_thr, **kw)[0]
        except TypeError:  # older transformers
            res = self.processor.post_process_grounded_object_detection(out, inputs.input_ids, box_threshold=self.box_thr, **kw)[0]
        labels = res.get("text_labels", res.get("labels"))
        boxes = res["boxes"].cpu().numpy()
        scores = res["scores"].cpu().numpy()
        return boxes, scores, [str(l) for l in labels]

    # ---- segmentation ----------------------------------------------------------------------
    def _masks(self, rgb: np.ndarray, boxes: np.ndarray) -> list[np.ndarray]:
        if len(boxes) == 0:
            return []
        r = self.sam(rgb[..., ::-1].copy(), bboxes=boxes.tolist(), verbose=False, device=self.device)[0]
        if r.masks is None:
            return [np.zeros(rgb.shape[:2], bool) for _ in boxes]
        return [m.astype(bool) for m in r.masks.data.cpu().numpy()]

    def predict(self, rgb: np.ndarray) -> tuple[list[Detection], list[Detection]]:
        """Returns (food_detections, plate_detections)."""
        h, w = rgb.shape[:2]
        boxes, scores, labels = self._detect(rgb)
        is_plate = np.array([any(p in l for p in PLATE_WORDS) and "food" not in l for l in labels], bool)
        is_food = np.array(["food" in l for l in labels], bool)

        # drop "food" boxes covering (almost) the whole image — usually the whole table
        area = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1]) if len(boxes) else np.zeros(0)
        is_food &= area < 0.95 * h * w

        fi = np.where(is_food)[0]
        fi = fi[_nms(boxes[fi], scores[fi], 0.6)] if len(fi) else fi
        pi = np.where(is_plate)[0]
        pi = pi[_nms(boxes[pi], scores[pi], 0.5)] if len(pi) else pi

        sel = np.concatenate([fi, pi]).astype(int)
        masks = self._masks(rgb, boxes[sel])
        dets = [Detection(kind="food" if k < len(fi) else "plate", mask=m,
                          bbox=tuple(int(v) for v in boxes[i]), score=float(scores[i]))
                for k, (i, m) in enumerate(zip(sel, masks))]
        foods = [d for d in dets if d.kind == "food" and d.mask.sum() > 0.001 * h * w]
        plates = [d for d in dets if d.kind == "plate" and d.mask.sum() > 0.01 * h * w]
        return self._dedupe_food(foods, plates), plates

    @staticmethod
    def _dedupe_food(foods: list[Detection], plates: list[Detection] | None = None,
                     container_iou: float = 0.85, max_lost: float = 0.5) -> list[Detection]:
        """Remove food masks that are
        (a) near-duplicates of a smaller kept mask;
        (b) a union of >=2 smaller food masks ("whole meal" box);
        (c) the container itself: IoU with a plate / bowl mask > `container_iou` AND it contains a smaller food mask
            (R-014: a bowl detected as "food" around the soup; a salad filling the whole plate must stay);
        (d) mostly made of a smaller kept mask: after making masks disjoint, more than `max_lost` of the area belongs
            to smaller masks (R-014: "soup + inner bowl wall" around the soup -> only the wall ring would be left).
        Kept masks are made disjoint (a pixel belongs to the smallest mask containing it)."""
        plates = plates or []
        foods = sorted(foods, key=lambda d: d.mask.sum())
        keep: list[Detection] = []
        for d in foods:
            a = d.mask.sum()
            covered = [k for k in keep if (k.mask & d.mask).sum() > 0.8 * k.mask.sum()]
            holds = [k for k in keep if k.bbox[0] >= d.bbox[0] - 4 and k.bbox[1] >= d.bbox[1] - 4
                     and k.bbox[2] <= d.bbox[2] + 4 and k.bbox[3] <= d.bbox[3] + 4]
            if holds and any((p.mask & d.mask).sum() / max((p.mask | d.mask).sum(), 1) > container_iou for p in plates):
                continue  # (c) container detected as food: another food lies inside its box (SAM bowl masks often
                          #     exclude the contents, so pixel containment is not enough); a dish filling the plate stays
            if any((k.mask & d.mask).sum() / (k.mask | d.mask).sum() > 0.7 for k in keep):
                continue  # (a) duplicate of a kept (smaller) mask
            if len(covered) >= 2 and sum(k.mask.sum() for k in covered) > 0.5 * a:
                continue  # (b) "whole meal" box containing individual items
            keep.append(d)
        taken = np.zeros_like(keep[0].mask) if keep else None
        out = []
        for d in keep:
            a = d.mask.sum()
            lost = (d.mask & taken).sum() / max(a, 1)
            if lost > max_lost:
                continue  # (d) wrapper around an already kept food
            d.mask = d.mask & ~taken
            taken |= d.mask
            out.append(d)
        return [d for d in out if d.mask.any()]
