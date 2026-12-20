"""Single shared instance of the ML pipeline (package `foodest`, see ml/).

- models are loaded once (lazily on the first analysis, or at startup with ML_PRELOAD=true);
- inference is serialised with a lock: one GPU, ~15 s per photo, parallel runs would only fight for VRAM;
- FastAPI runs sync endpoints in a thread pool, so the event loop is not blocked meanwhile.
Tests replace `get_pipeline` with a fake.
"""
from __future__ import annotations

import logging
import threading

from ..core.config import PROJECT_DIR, get_settings

log = logging.getLogger("foodest.ml")
_pipe = None
_load_lock = threading.Lock()
run_lock = threading.Lock()


class MLUnavailable(RuntimeError):
    pass


def get_pipeline():
    global _pipe
    s = get_settings()
    if not s.ml_enabled:
        raise MLUnavailable("ML is disabled (ML_ENABLED=false)")
    if _pipe is None:
        with _load_lock:
            if _pipe is None:
                if s.hf_offline:   # must be set before huggingface_hub is imported (read once at import time)
                    import os
                    os.environ.setdefault("HF_HUB_OFFLINE", "1")
                    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
                try:
                    from foodest.pipeline import FoodPipeline, PipelineConfig
                except ImportError as e:  # pragma: no cover
                    raise MLUnavailable("package 'foodest' is not installed: pip install -e ml") from e
                log.info("loading ML pipeline from %s ...", s.ml_config)
                try:
                    cfg_path = s.ml_config if s.ml_config.is_absolute() else PROJECT_DIR / s.ml_config
                    _pipe = FoodPipeline(PipelineConfig.from_yaml(cfg_path))
                except OSError as e:
                    if s.hf_offline:   # typical on a new machine: models are not in the local HF cache yet
                        raise MLUnavailable(
                            "Моделі ще не завантажені на цьому комп'ютері: встановіть HF_OFFLINE=false у .env, "
                            "перезапустіть бекенд і повторіть аналіз (перше завантаження ~3 ГБ)") from e
                    raise
                log.info("ML pipeline ready: %s", _pipe.version)
    return _pipe


def is_loaded() -> bool:
    return _pipe is not None
