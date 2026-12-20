# 08. Архітектура системи (стан на 2026-11-15)

Огляд для звіту й захисту: компоненти, потоки даних, конвеєр ML, БД. Деталі — у README кожної частини і в `docs/07-ml-pipeline.md`.

## 1. Компоненти

```mermaid
flowchart LR
  subgraph Clients
    W["Сайт<br/>React + Vite"]
    M["Мобільний застосунок<br/>React Native (Expo)"]
  end
  subgraph Server["Сервер (FastAPI)"]
    API["REST API v1<br/>auth · profile · analysis · meals · stats"]
    ML["ML-конвеєр foodest<br/>(у тому ж процесі, GPU)"]
    FS[("Файли<br/>data/uploads")]
  end
  DB[("MySQL 8.4<br/>Docker")]
  W -- "HTTPS / JSON, JWT" --> API
  M -- "HTTPS / JSON, JWT" --> API
  API -- "SQLAlchemy" --> DB
  API -- "analyze(photo)" --> ML
  API --- FS
  ML --- FS
```

| Компонент | Технології | Де |
|---|---|---|
| Сайт | React 19, Vite, Tailwind, ApexCharts | `frontend/` |
| Мобільний застосунок | Expo SDK 58, Expo Router, expo-image-picker, SecureStore | `mobile/` |
| API | FastAPI, Pydantic, SQLAlchemy 2, Alembic, JWT (bcrypt) | `backend/` |
| ML-конвеєр | PyTorch, HF transformers, Ultralytics (SAM 2), numpy/scipy, OpenCV | `ml/` (пакет `foodest`) |
| БД | MySQL 8.4 у Docker Compose | `docker-compose.yml` |
| Дослідження | Jupyter-ноутбуки, датасети Nutrition5k / ECUSTFD / Food-101 / FoodSeg103 | `notebooks/`, `eval/`, `docs/research/` |

## 2. Сценарій «аналіз фото»

```mermaid
sequenceDiagram
  actor U as Користувач
  participant C as Сайт / застосунок
  participant A as API (FastAPI)
  participant P as Конвеєр foodest
  participant D as MySQL
  U->>C: фото + діаметр тарілки
  C->>A: POST /api/v1/analysis (multipart, JWT)
  A->>A: перевірка, збереження фото (з EXIF)
  A->>P: analyze(image, plate_diameter_cm)
  P-->>A: страви: клас, об'єм, маса, ккал, БЖВ + overlay / depth
  A->>D: INSERT analyses (повний JSON, версія конвеєра)
  A-->>C: результат + URL зображень
  U->>C: виправляє клас / масу
  C->>A: POST /api/v1/meals (predicted_* + фактичні значення)
  A->>D: INSERT meals, meal_items (is_corrected)
```

## 3. ML-конвеєр (M1–M6)

```mermaid
flowchart TD
  I["Фото (≤1024 px) + EXIF"] --> S["M1a Grounding DINO<br/>'food. plate. bowl.' → рамки"]
  S --> SAM["M1a SAM 2.1 → маски<br/>страв і ємностей"]
  SAM --> CL["M1b SigLIP 2 + навчена голова C3<br/>(172 кл., старт від zero-shot)"]
  I --> DP["M2 Depth Pro<br/>метрична глибина + фокусна"]
  DP --> PC["M4 хмара точок"]
  SAM --> CT["M4 ємність: площина борту,<br/>тарілка / миска (дно-параболоїд)"]
  PC --> CT
  CT --> SC["M3 масштаб: діаметр тарілки<br/>(вказаний / типовий)"]
  SC --> V["M5 об'єм: карта висот, клітинка 2 мм<br/>+ запобіжник рельєфу (типова товщина)"]
  CL --> N["M6 маса = об'єм × густина<br/>ккал, Б, Ж, В"]
  V --> N
  N --> E["E: навчена поправка маси<br/>(якщо діаметр не вказано)"]
  E --> R["JSON + overlay + depth + 3D-хмара"]
```

Ключові рішення та їх обґрунтування (дослідження R-001…R-016):

| Рішення | Чому | Де підтверджено |
|---|---|---|
| Depth Pro замість Depth Anything V2 | менша похибка висоти їжі (1.0 vs 1.9–4.6 см), DAv2 «втискує» їжу | R-002 |
| Масштаб з діаметра тарілки, а не з моделі | моделі завищують відстань на крупних планах у 1.4–2.8 раза | R-002, R-003, R-005 |
| Площина борту + тип за глибиною дна | тарілка на підставці помилково ставала мискою (+182% маси) | R-003, `test_container.py` |
| Карта висот замість тріангуляції (AlexGraikos) | −3…5% систематичної похибки в тріангуляції | R-001 |
| Навчена голова на SigLIP + zero-shot | вирізи інгредієнтів: 38% → 73% top-1 | R-007, R-009 |
| **C3**: голова по всіх 172 класах, старт від zero-shot, + фото FPB (поділ по сесіях) | реальні фото: 72.9% vs 62.6% zero-shot vs 54.2% старий гібрид; донавчання енкодера (C4) не дало приросту | R-010, R-013, R-016 |
| Запобіжник рельєфу (типова товщина класу) | пласкі / вивернуті рельєфи давали масу ≈ 0; FPB bias −49% → −4% | R-012 |
| Відсіювання ємності та «обгорток» серед масок їжі | миска й стінка рахувались як страви; FPB MAPE 117 → 92% | R-014 |
| **E**: навчена поправка маси (лише без відомого діаметра) | FPB medAPE 59.6 → 38.9%; з відомим діаметром шкодить | R-015 |

## 4. Схема БД

```mermaid
erDiagram
  users ||--o| profiles : має
  users ||--o{ analyses : робить
  users ||--o{ meals : веде
  analyses |o--o{ meals : "джерело"
  meals ||--|{ meal_items : містить
  food_classes |o--o{ meal_items : "клас"
  users { int id PK; string email UK; string password_hash; bool is_verified; string verify_token }
  profiles { int user_id PK; enum gender; float height_cm; float weight_kg; float daily_kcal_goal; float default_plate_cm }
  food_classes { int id PK; string label UK; string name_uk; float kcal_100g; float protein_g; float fat_g; float carbs_g; float density_g_ml }
  analyses { string id PK; int user_id FK; string image_path; float plate_diameter_cm; enum status; string pipeline_version; json result }
  meals { int id PK; string public_id UK; int user_id FK; string analysis_id FK; enum meal_type; datetime eaten_at }
  meal_items { int id PK; string public_id UK; int meal_id FK; int food_class_id FK; float mass_g; float kcal; string predicted_label; float predicted_mass_g; bool is_corrected }
```

`analyses.result` зберігає повну відповідь конвеєра з версією, тому кожен результат відтворюваний. Пари `predicted_*` / фактичні значення в `meal_items` — це дані для майбутнього донавчання.

**Ідентифікатори в API.** Цілі `id` у `meals` і `meal_items` лишаються внутрішніми ключами для зв'язків. Назовні (URL `/meals/{id}`, поле `id` у відповідях) видно лише `public_id`: 12 випадкових url-safe символів (`secrets.token_urlsafe(9)`, 72 біти), тож записи не можна перебрати як 1, 2, 3. Аналізи від початку мають UUID. Міграція `a7c41e2b9d10` додала колонку й заповнила її для наявних рядків без видалення даних.

## 5. Безпека (порівняно з legacy)

| Legacy | Зараз |
|---|---|
| `GET /refresh` → `sudo reboot` без авторизації | прибрано |
| ключі й паролі в коді, БД `root` без пароля | `.env` (не в git), окремий користувач БД |
| фото доступні всім за передбачуваним URL | файли віддаються лише власнику після перевірки JWT |
| `img_link` → читання довільного файлу / URL | приймається лише завантажений файл, перевірка, що це зображення |
| `SECRET_KEY` за замовчуванням | випадковий ключ у `.env` |

## 6. Розгортання (локально)

```
docker compose up -d db                                              # MySQL
.venv/Scripts/python -m alembic -c backend/alembic.ini upgrade head  # схема
.venv/Scripts/python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0
cd frontend && npm run dev                                           # сайт :5173
cd mobile && npx expo start                                          # застосунок (Expo Go)
```
GPU: RTX 3050 6 ГБ; ~15 с на фото (з них ~10 с Depth Pro).
