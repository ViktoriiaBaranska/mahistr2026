# backend — FastAPI

REST API: авторизація, профіль, аналіз фото (ML-конвеєр `foodest`), щоденник харчування, статистика.
Legacy-версія (Flask) лежить у `_legacy/FoodCalorieEstimation/backend`.

## Запуск (з кореня проєкту)

```bash
# одноразово
.venv/Scripts/python -m pip install -e "backend[dev]"      # + ml: pip install -e "ml[dev]"
cp .env.example .env                                       # згенерувати SECRET_KEY

docker compose up -d db                                    # MySQL 8.4 на localhost:3307
.venv/Scripts/python -m alembic -c backend/alembic.ini upgrade head
.venv/Scripts/python -m uvicorn app.main:app --app-dir backend --reload
```

- Swagger UI: http://localhost:8000/docs
- OpenAPI: http://localhost:8000/openapi.json (імпорт у Postman: *Import → Link*)
- Без SMTP посилання для підтвердження пошти пишеться в лог сервера. Для локальної розробки можна вимкнути перевірку: `REQUIRE_EMAIL_VERIFICATION=false`.
- `ML_ENABLED=false` запускає API без моделей (для роботи над фронтендом). `/analysis` тоді відповідає 503.
- Моделі завантажуються при першому аналізі (~1 хв), або одразу при старті з `ML_PRELOAD=true`.

## Тести
```bash
cd backend && ../.venv/Scripts/python -m pytest
```
SQLite + тимчасова папка + штучний ML-конвеєр, тож GPU не потрібен (~6 с).

## Postman (сценарій API з перевірками)
```bash
# backend запущено з REQUIRE_EMAIL_VERIFICATION=false (ML може бути вимкнено)
postman collection run backend/postman/foodest.postman_collection.json -e backend/postman/local.postman_environment.json
```
17 запитів, 27 перевірок: реєстрація (+дублікат 409), вхід (+невірний пароль 401), профіль (+валідація 422), пошук класу,
створення прийому (нутрієнти, `is_corrected`), список, виправлення маси (ккал перераховано), статистика, видалення (+404), без токена (401).
Колекція генерується з `backend/postman/build_collection.py`.

## Структура
```
app/
  main.py               FastAPI, lifespan (seed food_classes, опційне завантаження ML)
  core/config.py        налаштування з .env (pydantic-settings)
  core/security.py      bcrypt, JWT
  db/models.py          SQLAlchemy-моделі (users, profiles, food_classes, analyses, meals, meal_items)
  db/session.py         engine / session
  schemas.py            Pydantic-схеми запитів/відповідей
  api/deps.py           get_db, current_user
  api/v1/*.py           роути
  services/ml.py        спільний екземпляр конвеєра + блокування GPU
  services/storage.py   файли (data/uploads/), віддаються лише власнику
  services/food_classes.py  seed з ml/.../food_classes.csv, розрахунок нутрієнтів
migrations/             Alembic
tests/                  pytest
```

## API (v1)

| Метод | Шлях | Опис |
|---|---|---|
| POST | `/auth/register` | реєстрація (+ профіль), лист з підтвердженням |
| GET | `/auth/verify/{token}` | підтвердження пошти (токен діє 48 год) |
| POST | `/auth/resend-verification` | повторний лист |
| POST | `/auth/login` | → `access_token` (JWT, Bearer) |
| GET | `/auth/me` | поточний користувач |
| GET/PUT | `/profile` | профіль (зріст, вага, ціль, ккал/день, **типовий діаметр тарілки**) |
| POST/GET | `/profile/avatar` | аватар |
| GET | `/food-classes?q=` | пошук класу (EN/UK) для ручного виправлення |
| POST | `/analysis` | фото (+ `plate_diameter_cm`) → страви, об'єм, маса, ккал, БЖВ |
| GET | `/analysis`, `/analysis/{id}` | історія / один аналіз |
| GET | `/analysis/{id}/files/{image\|overlay\|depth}` | зображення (тільки власник) |
| POST | `/meals` | прийом їжі (позиції з аналізу або вручну) |
| GET | `/meals?date_from=&date_to=` | прийоми за період (за замовчуванням — сьогодні) |
| GET/DELETE | `/meals/{id}` | один прийом / видалення |
| PATCH | `/meals/{id}/items/{item_id}` | виправити клас/масу, нутрієнти перераховуються, позиція позначається `is_corrected` |
| GET | `/stats/daily?date_from=&date_to=` | підсумки по днях (за замовчуванням 7 днів) |
| GET | `/health` | стан, чи завантажено ML |

**Час:** `eaten_at` — місцевий час користувача (без часового поясу). «Сьогодні» рахується за місцевою датою.
**Виправлення користувача** (`predicted_*` vs фактичні значення, `is_corrected`) зберігаються як майбутні дані для донавчання (варіанти C / E).
