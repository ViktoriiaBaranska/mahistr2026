"""M1b Food type classification of each segmented item.

Status: as-is (pretrained models) + own (wrappers, class list, prompt ensembling)
Classifiers (same interface: __call__(rgb, detections) fills label / label_conf / top_k):
  - ZeroShotFoodClassifier (variant B, default): SigLIP 2 (google/siglip2-*, Apache-2.0) image-text matching
    against our class list nutrition/food_classes.csv (Food-101 + staples + Ukrainian dishes). No training;
    a new class = one CSV row.
  - HFFoodClassifier: any HF image-classification model (e.g. nateraw/food, Food-101 ViT, Apache-2.0).
Planned (variant C): our own classifier trained once (notebooks/) and loaded via HFFoodClassifier from models/.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

from ..types import Detection


def crop_item(rgb: np.ndarray, det: Detection, pad: float = 0.12, mask_bg: bool = False) -> Image.Image:
    h, w = rgb.shape[:2]
    ys, xs = np.nonzero(det.mask)
    x1, x2, y1, y2 = xs.min(), xs.max(), ys.min(), ys.max()
    px, py = int((x2 - x1) * pad), int((y2 - y1) * pad)
    x1, y1, x2, y2 = max(0, x1 - px), max(0, y1 - py), min(w, x2 + px + 1), min(h, y2 + py + 1)
    img = rgb.copy()
    if mask_bg:
        img[~det.mask] = (img[~det.mask] * 0.3).astype(np.uint8)
    return Image.fromarray(img[y1:y2, x1:x2])


class HFFoodClassifier:
    def __init__(self, model: str = "nateraw/food", device: str | None = None, top_k: int = 3):
        import torch
        from transformers import AutoImageProcessor, AutoModelForImageClassification

        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.processor = AutoImageProcessor.from_pretrained(model)
        self.model = AutoModelForImageClassification.from_pretrained(model).to(self.device).eval()
        self.labels = [self.model.config.id2label[i] for i in range(len(self.model.config.id2label))]
        self.top_k = top_k
        self.name = model

    def classify(self, images: list[Image.Image]) -> list[list[tuple[str, float]]]:
        if not images:
            return []
        torch = self.torch
        inputs = self.processor(images=images, return_tensors="pt").to(self.device)
        with torch.inference_mode():
            probs = self.model(**inputs).logits.softmax(-1).cpu().numpy()
        out = []
        for p in probs:
            idx = np.argsort(p)[::-1][: self.top_k]
            out.append([(self.labels[i], float(p[i])) for i in idx])
        return out

    def __call__(self, rgb: np.ndarray, dets: list[Detection]) -> None:
        """Fills label / label_conf / top_k of each detection in place."""
        res = self.classify([crop_item(rgb, d) for d in dets])
        for d, r in zip(dets, res):
            d.top_k = r
            d.label, d.label_conf = r[0]


TEMPLATES = ("a photo of {}, a type of food.", "a close-up photo of {} on a plate.")


class ZeroShotFoodClassifier:
    """SigLIP 2 classifier. Without `head_path`: pure zero-shot (variant B).

    With `head_path` (variant C1 / hybrid H, see notebooks 06 and 08): a linear head trained once on SigLIP image
    embeddings (models/classifier/siglip2_linear_head.npz) predicts the 140 classes that have training data; if its
    top probability is below `tau`, the decision falls back to zero-shot over all classes (Ukrainian dishes etc.).
    Both share one image embedding, so the head costs ~nothing at inference.
    """

    def __init__(self, model: str = "google/siglip2-base-patch16-224", classes_csv: str | None = None,
                 device: str | None = None, top_k: int = 3, head_path: str | None = None, tau: float = 0.35):
        import csv
        from importlib import resources

        import torch
        from transformers import AutoModel, AutoProcessor

        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        dtype = torch.float16 if self.device == "cuda" else torch.float32
        self.processor = AutoProcessor.from_pretrained(model)
        self.model = AutoModel.from_pretrained(model, dtype=dtype).to(self.device).eval()
        self.dtype, self.top_k, self.name = dtype, top_k, model

        f = open(classes_csv, encoding="utf-8") if classes_csv else             resources.files("foodest.nutrition").joinpath("food_classes.csv").open(encoding="utf-8")
        with f:
            rows = list(csv.DictReader(f))
        self.labels = [r["label"] for r in rows]
        prompts = [r.get("prompt") or r["label"].replace("_", " ") for r in rows]
        with torch.inference_mode():
            embs = []
            for t in TEMPLATES:
                txt = self.processor(text=[t.format(p) for p in prompts], padding="max_length", max_length=64,
                                     truncation=True, return_tensors="pt").to(self.device)
                e = self.model.get_text_features(**txt)
                e = getattr(e, "pooler_output", e)
                embs.append(torch.nn.functional.normalize(e.float(), dim=-1))
            self.text = torch.nn.functional.normalize(torch.stack(embs).mean(0), dim=-1)
            self.scale = self.model.logit_scale.exp().float()
            self.bias = self.model.logit_bias.float()
        self.head = None
        self.tau = tau
        self.last_sources: list[str] = []
        if head_path:
            h = np.load(head_path)
            self.head = (torch.tensor(h["W"], device=self.device), torch.tensor(h["b"], device=self.device),
                         [str(x) for x in h["labels"]])
            from pathlib import Path as _P
            self.name = f"{model}+{_P(head_path).stem}(tau={tau})"

    def classify(self, images: list[Image.Image]) -> list[list[tuple[str, float]]]:
        if not images:
            return []
        torch = self.torch
        inputs = self.processor(images=images, return_tensors="pt").to(self.device)
        inputs = {k: (v.to(self.dtype) if v.is_floating_point() else v) for k, v in inputs.items()}
        with torch.inference_mode():
            e = self.model.get_image_features(**inputs)
            e = getattr(e, "pooler_output", e)
            img = torch.nn.functional.normalize(e.float(), dim=-1)
            probs = (img @ self.text.T * self.scale + self.bias).softmax(-1).cpu().numpy()
            head_probs = None
            if self.head is not None:
                W, b, _ = self.head
                head_probs = (img @ W.T + b).softmax(-1).cpu().numpy()
        out, self.last_sources = [], []
        for n, p in enumerate(probs):
            if head_probs is not None and head_probs[n].max() >= self.tau:
                hl, hp = self.head[2], head_probs[n]
                idx = np.argsort(hp)[::-1][: self.top_k]
                out.append([(hl[i], float(hp[i])) for i in idx])
                self.last_sources.append("trained_head")
                continue
            idx = np.argsort(p)[::-1][: self.top_k]
            out.append([(self.labels[i], float(p[i])) for i in idx])
            self.last_sources.append("zero_shot")
        return out

    __call__ = HFFoodClassifier.__call__
