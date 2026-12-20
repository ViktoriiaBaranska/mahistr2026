"""Test setup: SQLite DB + temp storage + fake ML pipeline (no GPU / models needed)."""
import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="foodest_test_"))
os.environ.update(ENVIRONMENT="test", DATABASE_URL=f"sqlite:///{(_tmp / 'test.db').as_posix()}",
                  STORAGE_DIR=str(_tmp / "uploads"), SECRET_KEY="test-secret-key-at-least-32-bytes-long!!", SMTP_HOST="",
                  REQUIRE_EMAIL_VERIFICATION="true")

import io  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.db.models import User  # noqa: E402
from app.db.session import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services import ml  # noqa: E402
from app.services.food_classes import seed_food_classes  # noqa: E402


class FakeResult:
    pipeline_version = "fake-1"

    def __init__(self, out_dir, stem):
        Image.new("RGB", (32, 32), "red").save(Path(out_dir) / f"{stem}_overlay.jpg")

    def to_dict(self):
        return {"pipeline_version": self.pipeline_version,
                "items": [{"label": "white_rice", "label_conf": 0.97, "top_k": [{"label": "white_rice", "conf": 0.97}],
                           "bbox": [1, 2, 30, 31], "area_px": 500, "volume_ml": 250.0, "density_g_ml": 0.8,
                           "mass_g": 200.0, "kcal": 260.0, "protein_g": 5.4, "fat_g": 0.6, "carbs_g": 57.0,
                           "volume_method": "elevation_grid+plate", "max_height_cm": 4.0, "nutrition_matched": True}],
                "totals": {"mass_g": 200.0, "kcal": 260.0}, "scale": {"method": "plate_prior"}, "plane": {},
                "intrinsics": {}, "timings_ms": {}, "warnings": [], "artifacts": {"overlay": "result_overlay.jpg"}}


class FakePipeline:
    version = "fake-1"
    calls = []

    def analyze(self, image, plate_diameter_cm=None, out_dir=None, stem="analysis"):
        self.calls.append(plate_diameter_cm)
        return FakeResult(out_dir, stem)


@pytest.fixture(scope="session", autouse=True)
def _db():
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_food_classes(db)
    ml._pipe = FakePipeline()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def jpeg_bytes() -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (64, 48), (200, 180, 150)).save(b, "JPEG")
    return b.getvalue()


@pytest.fixture
def make_user(client):
    """Registers + verifies + logs in a user; returns auth headers."""
    counter = {"n": 0}

    def _make(email=None, password="password123"):
        counter["n"] += 1
        email = email or f"user{counter['n']}_{os.urandom(3).hex()}@example.com"
        r = client.post("/api/v1/auth/register", json={"email": email, "password": password, "first_name": "Test"})
        assert r.status_code == 201, r.text
        with SessionLocal() as db:
            token = db.query(User).filter_by(email=email).one().verify_token
        assert client.get(f"/api/v1/auth/verify/{token}").status_code == 200
        r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        return {"Authorization": f"Bearer {r.json()['access_token']}"}
    return _make
