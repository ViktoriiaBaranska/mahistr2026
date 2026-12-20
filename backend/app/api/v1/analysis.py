"""Photo analysis: upload -> ML pipeline -> stored result (+ overlay / depth images)."""
from __future__ import annotations

import logging
import time

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select

from ...core.config import get_settings
from ...db.models import Analysis, AnalysisStatus, FoodClass
from ...schemas import AnalysisItem, AnalysisOut
from ...services import ml, storage
from ..deps import DB, CurrentUser

log = logging.getLogger("foodest.analysis")
router = APIRouter(prefix="/analysis", tags=["analysis"])
FILES = {"image": "image.jpg", "overlay": "result_overlay.jpg", "depth": "result_depth.png", "cloud": "result_cloud.bin"}


def to_out(a: Analysis, db) -> AnalysisOut:
    base = f"/api/v1/analysis/{a.id}/files"
    r = a.result or {}
    classes = {fc.label: fc for fc in db.scalars(select(FoodClass).where(
        FoodClass.label.in_([i["label"] for i in r.get("items", [])])))} if r.get("items") else {}
    items = []
    for i in r.get("items", []):
        fc = classes.get(i["label"])
        items.append(AnalysisItem(**{k: i[k] for k in AnalysisItem.model_fields if k in i},
                                  name_uk=fc.name_uk if fc else None, food_class_id=fc.id if fc else None))
    arts = r.get("artifacts", {})
    return AnalysisOut(id=a.id, status=a.status.value, created_at=a.created_at, plate_diameter_cm=a.plate_diameter_cm,
                       pipeline_version=a.pipeline_version, duration_ms=a.duration_ms, items=items,
                       totals=r.get("totals", {}), scale=r.get("scale", {}), warnings=r.get("warnings", []),
                       image_url=f"{base}/image", overlay_url=f"{base}/overlay" if "overlay" in arts else None,
                       depth_url=f"{base}/depth" if "depth" in arts else None,
                       cloud_url=f"{base}/cloud" if "cloud" in arts else None, error=a.error)


@router.post("", response_model=AnalysisOut, status_code=status.HTTP_201_CREATED)
def create_analysis(user: CurrentUser, db: DB, image: UploadFile = File(...),
                    plate_diameter_cm: float | None = Form(default=None, gt=5, lt=50)):
    """Analyse a food photo (~10-20 s on GPU). `plate_diameter_cm` greatly improves accuracy;
    if omitted, the user's default plate size from the profile is used, else a typical size is assumed."""
    data = image.file.read()
    if len(data) > get_settings().max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Файл завеликий")
    if plate_diameter_cm is None and user.profile is not None:
        plate_diameter_cm = user.profile.default_plate_cm
    try:
        pipe = ml.get_pipeline()
    except ml.MLUnavailable as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e))

    a = Analysis(user_id=user.id, image_path="", plate_diameter_cm=plate_diameter_cm, status=AnalysisStatus.failed)
    db.add(a)
    db.flush()                                    # assigns the id
    folder = storage.analysis_dir(user.id, a.id)
    try:
        img_path = storage.save_image(data, folder / FILES["image"])
    except Exception:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Непідтримуваний або пошкоджений файл зображення")
    a.image_path = storage.rel(img_path)

    t0 = time.perf_counter()
    try:
        with ml.run_lock:
            res = pipe.analyze(img_path, plate_diameter_cm=plate_diameter_cm, out_dir=folder, stem="result")
        a.result, a.status, a.pipeline_version = res.to_dict(), AnalysisStatus.done, res.pipeline_version
    except Exception as e:  # keep the record, report the failure
        log.exception("analysis %s failed", a.id)
        a.error = f"{type(e).__name__}: {e}"
    a.duration_ms = (time.perf_counter() - t0) * 1e3
    db.commit()
    return to_out(a, db)


@router.get("", response_model=list[AnalysisOut])
def list_analyses(user: CurrentUser, db: DB, limit: int = 20):
    rows = db.scalars(select(Analysis).where(Analysis.user_id == user.id)
                      .order_by(Analysis.created_at.desc()).limit(min(limit, 100))).all()
    return [to_out(a, db) for a in rows]


def _own(db, user, analysis_id: str) -> Analysis:
    a = db.get(Analysis, analysis_id)
    if a is None or a.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Аналіз не знайдено")
    return a


@router.get("/{analysis_id}", response_model=AnalysisOut)
def get_analysis(analysis_id: str, user: CurrentUser, db: DB):
    return to_out(_own(db, user, analysis_id), db)


@router.get("/{analysis_id}/files/{kind}")
def get_file(analysis_id: str, kind: str, user: CurrentUser, db: DB):
    a = _own(db, user, analysis_id)
    if kind not in FILES:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Невідомий файл")
    path = storage.analysis_dir(user.id, a.id) / FILES[kind]
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Файл відсутній")
    return FileResponse(path)
