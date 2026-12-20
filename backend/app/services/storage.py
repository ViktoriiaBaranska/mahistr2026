"""Local file storage under settings.storage_dir (data/uploads/, not in git).

Layout:  analyses/<user_id>/<analysis_id>/image.jpg (+ pipeline artifacts) ;  avatars/<user_id>.jpg
Files are served only through authenticated endpoints (owner check), never as a public static dir.
"""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageOps

from ..core.config import get_settings


def root() -> Path:
    p = Path(get_settings().storage_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def analysis_dir(user_id: int, analysis_id: str) -> Path:
    d = root() / "analyses" / str(user_id) / analysis_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_image(data: bytes, path: Path, max_side: int | None = None, keep_exif: bool = True) -> Path:
    """Validate + save as JPEG. EXIF is kept for analysis images (focal length is used by the pipeline)."""
    img = Image.open(io.BytesIO(data))
    img.verify()                                    # raises on broken / non-image data
    img = Image.open(io.BytesIO(data))
    exif = img.info.get("exif") if keep_exif else None
    if not keep_exif:
        img = ImageOps.exif_transpose(img)
    img = img.convert("RGB")
    if max_side and max(img.size) > max_side:
        img.thumbnail((max_side, max_side))
    kw = {"exif": exif} if exif else {}
    img.save(path, "JPEG", quality=92, **kw)
    return path


def rel(path: Path) -> str:
    return str(path.relative_to(root())).replace("\\", "/")


def abs_path(relative: str) -> Path:
    p = (root() / relative).resolve()
    if root().resolve() not in p.parents:
        raise ValueError("path outside storage")
    return p
