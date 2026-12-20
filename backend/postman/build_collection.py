"""Generates foodest.postman_collection.json — an end-to-end API scenario with tests.

Run (backend started with REQUIRE_EMAIL_VERIFICATION=false; ML may be off):
    postman collection run backend/postman/foodest.postman_collection.json -e backend/postman/local.postman_environment.json
"""
import json
from pathlib import Path

HERE = Path(__file__).parent


def req(name, method, path, body=None, tests="", pre="", auth=True, form=None):
    r = {"name": name, "request": {"method": method, "header": [], "url": {
        "raw": "{{baseUrl}}" + path, "host": ["{{baseUrl}}"], "path": [p for p in path.split("?")[0].strip("/").split("/")]}}}
    if "?" in path:
        r["request"]["url"]["query"] = [{"key": k, "value": v} for k, v in (q.split("=") for q in path.split("?")[1].split("&"))]
    if auth:
        r["request"]["auth"] = {"type": "bearer", "bearer": [{"key": "token", "value": "{{token}}", "type": "string"}]}
    else:
        r["request"]["auth"] = {"type": "noauth"}
    if body is not None:
        r["request"]["header"].append({"key": "Content-Type", "value": "application/json"})
        r["request"]["body"] = {"mode": "raw", "raw": json.dumps(body, ensure_ascii=False, indent=1)}
    if form is not None:
        r["request"]["body"] = {"mode": "formdata", "formdata": form}
    ev = []
    if pre:
        ev.append({"listen": "prerequest", "script": {"type": "text/javascript", "exec": pre.strip().splitlines()}})
    if tests:
        ev.append({"listen": "test", "script": {"type": "text/javascript", "exec": tests.strip().splitlines()}})
    if ev:
        r["event"] = ev
    return r


items = [
    req("health", "GET", "/health", auth=False, tests="""
pm.test("200", () => pm.response.to.have.status(200));
pm.test("status ok", () => pm.expect(pm.response.json().status).to.eql("ok"));
"""),
    req("register", "POST", "/auth/register", auth=False,
        body={"email": "{{email}}", "password": "password123", "first_name": "Postman", "height_cm": 175, "weight_kg": 70},
        pre="""pm.environment.set("email", `pm_${Date.now()}@example.com`);""",
        tests="""pm.test("201 created", () => pm.response.to.have.status(201));"""),
    req("register duplicate -> 409", "POST", "/auth/register", auth=False,
        body={"email": "{{email}}", "password": "password123", "first_name": "Postman"},
        tests="""pm.test("409", () => pm.response.to.have.status(409));"""),
    req("login wrong password -> 401", "POST", "/auth/login", auth=False,
        body={"email": "{{email}}", "password": "wrong-password"},
        tests="""pm.test("401", () => pm.response.to.have.status(401));"""),
    req("login", "POST", "/auth/login", auth=False, body={"email": "{{email}}", "password": "password123"}, tests="""
pm.test("200", () => pm.response.to.have.status(200));
const t = pm.response.json().access_token;
pm.test("token", () => pm.expect(t).to.be.a("string"));
pm.environment.set("token", t);
"""),
    req("me", "GET", "/auth/me", tests="""
pm.test("200", () => pm.response.to.have.status(200));
pm.test("email", () => pm.expect(pm.response.json().email).to.eql(pm.environment.get("email")));
"""),
    req("profile update", "PUT", "/profile", body={"daily_kcal_goal": 2000, "default_plate_cm": 26}, tests="""
pm.test("200", () => pm.response.to.have.status(200));
pm.test("goal saved", () => pm.expect(pm.response.json().profile.daily_kcal_goal).to.eql(2000));
"""),
    req("profile invalid -> 422", "PUT", "/profile", body={"weight_kg": -5},
        tests="""pm.test("422", () => pm.response.to.have.status(422));"""),
    req("food classes search", "GET", "/food-classes?q=rice", tests="""
pm.test("200", () => pm.response.to.have.status(200));
const rice = pm.response.json().find(c => c.label === "white_rice");
pm.test("white_rice found", () => pm.expect(rice).to.be.an("object"));
pm.environment.set("rice_id", rice.id);
"""),
    req("create meal", "POST", "/meals",
        body={"meal_type": "lunch", "items": [{"food_class_id": "{{rice_id}}", "mass_g": 200,
                                                "predicted_label": "white_rice", "predicted_mass_g": 180}]},
        tests="""
pm.test("201", () => pm.response.to.have.status(201));
const m = pm.response.json();
pm.test("nutrients computed", () => pm.expect(m.totals.kcal).to.be.above(100));
pm.test("marked as corrected (mass differs)", () => pm.expect(m.items[0].is_corrected).to.eql(true));
pm.environment.set("meal_id", m.id); pm.environment.set("item_id", m.items[0].id);
pm.environment.set("kcal_200", m.totals.kcal);
"""),
    req("list meals today", "GET", "/meals", tests="""
pm.test("200", () => pm.response.to.have.status(200));
pm.test("contains meal", () => pm.expect(pm.response.json().map(m => m.id)).to.include(pm.environment.get("meal_id")));
"""),
    req("correct item mass", "PATCH", "/meals/{{meal_id}}/items/{{item_id}}", body={"mass_g": 100}, tests="""
pm.test("200", () => pm.response.to.have.status(200));
const k = pm.response.json().items[0].kcal;
pm.test("kcal halved", () => pm.expect(Math.abs(k - pm.environment.get("kcal_200") / 2)).to.be.below(1));
"""),
    req("daily stats", "GET", "/stats/daily", tests="""
pm.test("200", () => pm.response.to.have.status(200));
pm.test("7 days", () => pm.expect(pm.response.json().length).to.eql(7));
"""),
    req("analysis (ML may be off)", "POST", "/analysis", form=[], tests="""
pm.test("422 without image (or 503 if ML is off)", () => pm.expect(pm.response.code).to.be.oneOf([422, 503]));
"""),
    req("delete meal", "DELETE", "/meals/{{meal_id}}", tests="""pm.test("204", () => pm.response.to.have.status(204));"""),
    req("deleted -> 404", "GET", "/meals/{{meal_id}}", tests="""pm.test("404", () => pm.response.to.have.status(404));"""),
    req("no token -> 401", "GET", "/meals", auth=False, tests="""pm.test("401", () => pm.response.to.have.status(401));"""),
]

collection = {
    "info": {"name": "FoodEstimation API v1", "description": "End-to-end scenario with tests. Generated by build_collection.py",
             "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
    "item": items,
}
env = {"name": "FoodEstimation local", "values": [
    {"key": "baseUrl", "value": "http://localhost:8000/api/v1", "enabled": True},
    {"key": "token", "value": "", "enabled": True}, {"key": "email", "value": "", "enabled": True}]}
(HERE / "foodest.postman_collection.json").write_text(json.dumps(collection, ensure_ascii=False, indent=1), encoding="utf-8")
(HERE / "local.postman_environment.json").write_text(json.dumps(env, indent=1), encoding="utf-8")
print("ok", len(items), "requests")
