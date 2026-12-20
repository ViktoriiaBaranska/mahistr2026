"""M2 Metric depth (+ focal length when the model predicts it).

Status: as-is (models) + own (wrapper, EXIF intrinsics, model-agnostic post-processing)
Supported (HF transformers):
  - Apple Depth Pro, apple/DepthPro-hf — sharp metric depth + focal length estimate (Apple ML research licence)
  - Depth Anything V2 Metric Indoor, depth-anything/Depth-Anything-V2-Metric-Indoor-{Small,Base,Large}-hf
    (Small: Apache-2.0; Base/Large: CC-BY-NC-4.0)
"""
from __future__ import annotations

import numpy as np
from PIL import Image

from ..types import Intrinsics

FULL_FRAME_DIAG_MM = 43.27
DEFAULT_F35_MM = 26.0  # typical smartphone main camera (35 mm equivalent)

ALIASES = {
    "small": "depth-anything/Depth-Anything-V2-Metric-Indoor-Small-hf",
    "base": "depth-anything/Depth-Anything-V2-Metric-Indoor-Base-hf",
    "large": "depth-anything/Depth-Anything-V2-Metric-Indoor-Large-hf",
    "depthpro": "apple/DepthPro-hf",
}


def exif_f35(img: Image.Image) -> float | None:
    try:
        exif = img.getexif()
        v = exif.get_ifd(0x8769).get(41989) or exif.get(41989)  # FocalLengthIn35mmFilm
        return float(v) if v else None
    except Exception:
        return None


def intrinsics_from_f35(f35: float, size: tuple[int, int], source: str) -> Intrinsics:
    """f_px = f35 * diag_px / 43.27 (35 mm equivalent is defined by the diagonal -> orientation independent)."""
    w, h = size
    f = f35 * np.hypot(w, h) / FULL_FRAME_DIAG_MM
    return Intrinsics(fx=f, fy=f, cx=w / 2.0, cy=h / 2.0, source=f"{source}:{f35:.0f}mm")


def intrinsics_from_exif(img: Image.Image, size: tuple[int, int]) -> Intrinsics:
    f35 = exif_f35(img)
    return intrinsics_from_f35(f35 or DEFAULT_F35_MM, size, "exif" if f35 else "default_f35")


class DepthModel:
    """Any HF depth-estimation model; returns metric depth and, if available, the predicted focal length."""

    def __init__(self, name: str = "depthpro", device: str | None = None, fp16: bool = True):
        import torch
        from transformers import AutoImageProcessor, AutoModelForDepthEstimation

        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.name = ALIASES.get(name, name)
        self.processor = AutoImageProcessor.from_pretrained(self.name)
        self.dtype = torch.float16 if (fp16 and self.device == "cuda") else torch.float32
        self.model = AutoModelForDepthEstimation.from_pretrained(self.name, dtype=self.dtype).to(self.device).eval()

    def predict(self, rgb: np.ndarray) -> tuple[np.ndarray, float | None]:
        """RGB uint8 HxWx3 -> (depth in metres HxW float32, focal length in pixels of the input or None)."""
        torch = self.torch
        h, w = rgb.shape[:2]
        inputs = self.processor(images=Image.fromarray(rgb), return_tensors="pt")
        inputs = {k: v.to(self.device, self.dtype) if v.is_floating_point() else v.to(self.device)
                  for k, v in inputs.items()}
        with torch.inference_mode():
            out = self.model(**inputs)
        for k in ("predicted_depth", "field_of_view"):
            v = getattr(out, k, None)
            if v is not None:
                setattr(out, k, v.float())
        post = self.processor.post_process_depth_estimation(out, target_sizes=[(h, w)])[0]
        depth = post["predicted_depth"].float().clamp_min(1e-3).cpu().numpy().astype(np.float32)
        focal = post.get("focal_length")
        focal = float(focal) if focal is not None else None
        return depth, focal


# backwards compatible name
def DepthAnythingMetric(size: str = "small", device: str | None = None, fp16: bool = True) -> DepthModel:
    return DepthModel(size, device=device, fp16=fp16)
