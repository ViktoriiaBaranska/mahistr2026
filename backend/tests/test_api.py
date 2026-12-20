from datetime import date, datetime, timedelta

from conftest import FakePipeline, jpeg_bytes

API = "/api/v1"


def test_health(client):
    assert client.get(f"{API}/health").json()["status"] == "ok"


def test_register_login_flow(client):
    body = {"email": "Flow@Example.com", "password": "password123", "first_name": "Іван", "height_cm": 180}
    assert client.post(f"{API}/auth/register", json=body).status_code == 201
    assert client.post(f"{API}/auth/register", json=body).status_code == 409           # duplicate
    r = client.post(f"{API}/auth/login", json={"email": "flow@example.com", "password": "password123"})
    assert r.status_code == 403                                                        # not verified yet
    assert client.get(f"{API}/auth/verify/wrong-token").status_code == 400
    r = client.post(f"{API}/auth/login", json={"email": "flow@example.com", "password": "wrong-pass"})
    assert r.status_code == 401


def test_verify_link_opened_twice(client):
    from app.db.models import User
    from app.db.session import SessionLocal
    client.post(f"{API}/auth/register", json={"email": "twice@example.com", "password": "password123", "first_name": "T"})
    with SessionLocal() as db:
        token = db.query(User).filter_by(email="twice@example.com").one().verify_token
    assert client.get(f"{API}/auth/verify/{token}").json()["message"] == "Пошту підтверджено"
    r = client.get(f"{API}/auth/verify/{token}")              # second open: not an error
    assert r.status_code == 200 and "вже" in r.json()["message"]
    assert client.post(f"{API}/auth/login", json={"email": "twice@example.com", "password": "password123"}).status_code == 200


def test_auth_required(client):
    for path in ("/auth/me", "/profile", "/meals", "/analysis", "/food-classes", "/stats/daily"):
        assert client.get(API + path).status_code == 401, path
    assert client.get(f"{API}/profile", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_profile(client, make_user):
    h = make_user()
    me = client.get(f"{API}/auth/me", headers=h).json()
    assert me["is_verified"] and me["profile"] is not None
    r = client.put(f"{API}/profile", headers=h, json={"weight_kg": 72.5, "default_plate_cm": 26, "first_name": "Оля"})
    assert r.status_code == 200 and r.json()["profile"]["weight_kg"] == 72.5 and r.json()["first_name"] == "Оля"
    assert client.put(f"{API}/profile", headers=h, json={"weight_kg": -1}).status_code == 422
    assert client.post(f"{API}/profile/avatar", headers=h, files={"file": ("a.jpg", jpeg_bytes(), "image/jpeg")}).status_code == 200
    assert client.get(f"{API}/profile/avatar", headers=h).headers["content-type"] == "image/jpeg"
    bad = client.post(f"{API}/profile/avatar", headers=h, files={"file": ("a.jpg", b"not an image", "image/jpeg")})
    assert bad.status_code == 400


def test_food_classes(client, make_user):
    h = make_user()
    r = client.get(f"{API}/food-classes", headers=h, params={"q": "рис"}).json()
    assert any(fc["label"] == "white_rice" for fc in r)
    assert len(client.get(f"{API}/food-classes", headers=h, params={"limit": 500}).json()) >= 170


def test_analysis_and_meal_flow(client, make_user):
    h, other = make_user(), make_user()
    client.put(f"{API}/profile", headers=h, json={"default_plate_cm": 24})
    r = client.post(f"{API}/analysis", headers=h, files={"image": ("p.jpg", jpeg_bytes(), "image/jpeg")})
    assert r.status_code == 201, r.text
    a = r.json()
    assert a["status"] == "done" and a["items"][0]["food_class_id"] and a["items"][0]["name_uk"]
    assert FakePipeline.calls[-1] == 24                       # profile default plate was used
    assert client.get(a["overlay_url"], headers=h).status_code == 200
    assert client.get(a["image_url"], headers=h).status_code == 200
    assert client.get(a["image_url"], headers=other).status_code == 404        # not the owner
    assert client.get(f"{API}/analysis/{a['id']}", headers=other).status_code == 404

    it = a["items"][0]
    meal = client.post(f"{API}/meals", headers=h, json={
        "meal_type": "lunch", "analysis_id": a["id"],
        "items": [{"food_class_id": it["food_class_id"], "mass_g": it["mass_g"],
                   "predicted_label": it["label"], "predicted_mass_g": it["mass_g"]},
                  {"name": "чай з цукром", "mass_g": 250, "kcal": 40, "protein_g": 0, "fat_g": 0, "carbs_g": 10}]})
    assert meal.status_code == 201, meal.text
    m = meal.json()
    assert m["items"][0]["is_corrected"] is False and m["totals"]["kcal"] > 40
    assert client.get(f"{API}/meals/{m['id']}", headers=other).status_code == 404

    # correct the mass -> nutrients recomputed, item flagged as corrected
    item_id = m["items"][0]["id"]
    r = client.patch(f"{API}/meals/{m['id']}/items/{item_id}", headers=h, json={"mass_g": 100})
    upd = r.json()["items"][0]
    assert upd["is_corrected"] and abs(upd["kcal"] - m["items"][0]["kcal"] / 2) < 1

    today = date.today().isoformat()
    assert len(client.get(f"{API}/meals", headers=h).json()) == 1
    stats = client.get(f"{API}/stats/daily", headers=h).json()
    assert len(stats) == 7 and stats[-1]["meals"] == 1 and stats[-1]["kcal"] > 0
    assert client.delete(f"{API}/meals/{m['id']}", headers=h).status_code == 204
    assert client.get(f"{API}/meals", headers=h, params={"date_from": today}).json() == []


def test_meal_validation(client, make_user):
    h = make_user()
    # no food class and no nutrients -> 422
    r = client.post(f"{API}/meals", headers=h, json={"items": [{"name": "щось", "mass_g": 100}]})
    assert r.status_code == 422
    r = client.post(f"{API}/meals", headers=h, json={"items": [{"food_class_id": 999999, "mass_g": 100}]})
    assert r.status_code == 422
    yesterday = (datetime.now() - timedelta(days=1)).isoformat()
    r = client.post(f"{API}/meals", headers=h, json={"eaten_at": yesterday, "meal_type": "dinner",
                                                     "items": [{"food_class_id": 1, "mass_g": 50}]})
    assert r.status_code == 201
    assert client.get(f"{API}/meals", headers=h).json() == []        # default = today only
