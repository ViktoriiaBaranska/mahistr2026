# 03. Цільова архітектура (v2)

Основа: `docs/source/3D_Calorie_Estimation_Pipeline_UA.docx`. Від тієї схеми ця версія відрізняється тим, що врізана під реальні обмеження: короткий дедлайн («без фанатизму»), одне фото, GPU **RTX 3050 6 ГБ** (+ Google Colab за потреби), сучасний Python, готові моделі з вільною ліцензією замість навчання з нуля. Генеративні 3D-моделі (TripoSR) і мультиракурсну реконструкцію (MASt3R) винесено в «розширення».

## 1. ML-конвеєр

```
[1 RGB фото (+EXIF)] 
   │
   ├─► M1 Сегментація + класифікація ─► маски Mᵢ, клас cᵢ, впевненість
   ├─► M2 Метрична глибина ───────────► depth D (м), фокусна f
   ├─► M3 Еталон масштабу (тарілка / ID-картка) ─► перевірка/корекція масштабу s
   │
   ▼
 M4 Геометрія: D → point cloud → RANSAC-площина стола/тарілки → вирівнювання (нормаль ‖ Z)
   ▼
 M5 Об'єм для кожної маски: SOR-фільтр → elevation map (Σ h·Δx·Δy)  | alpha-shape для «штучних» об'єктів
   ▼
 M6 Нутрієнти: Vᵢ × ρ(cᵢ) × k_пористості → масa → ккал / Б / Ж / В (USDA FDC)
   ▼
 JSON-результат + артефакти (маски, depth, хмара) для збереження та візуалізації
```

| Модуль | Рекомендований вибір (старт) | Альтернативи | Звідки береться |
|---|---|---|---|
| M1 Сегментація | **YOLO11-seg** (ultralytics), fine-tune на FoodSeg103 / UECFoodPix | Grounding DINO + SAM 2 (без навчання, повільніше) | pip-пакет, **наше** донавчання |
| M1 Класифікація | клас із YOLO11-seg; за потреби **переписаний** власний класифікатор на кропах (ноутбук у `notebooks/`) | SigLIP zero-shot | own / pip |
| M2 Глибина | **Depth Anything V2 Metric Indoor**, Small (Apache-2.0, ~25M параметрів, легко влазить у 6 ГБ); Base/Large (CC-BY-NC, для дослідження ок) | Apple Depth Pro (перевірити, чи влізе в 6 ГБ у fp16; інакше Colab), Metric3D v2 | HF, as-is |
| M3 Масштаб | ellipse detection тарілки (**портуємо ідею** з AlexGraikos) + наш детектор ID-картки (OpenCV) | ArUco-маркер для власного датасету | modified / own |
| M4 Геометрія | numpy + **Open3D** (`segment_plane` RANSAC, SOR) | PCA-площина з `point_cloud_utils.py` | **own** (з посиланням на ідею) |
| M5 Об'єм | elevation map 1×1 мм (сипкі, супи) + alpha-shape (опуклі) | Delaunay `pc_to_volume` AlexGraikos (baseline) | **own** |
| M6 Нутрієнти | одна таблиця `food_classes` у БД: клас → USDA FDC id, ρ, k, ккал/100 г | — | own (дані USDA / FAO INFOODS) |

**Принцип:** кожен модуль є окремим класом з однаковим інтерфейсом (`predict(image) -> Result`). Через це варіанти A / C перемикаються конфігом, а не переписуванням коду.

**Залізо (RTX 3050, 6 ГБ):** інференс YOLO11-seg (s/m) + Depth Anything V2 Small/Base йде локально. Fine-tune YOLO11-seg s/m на 6 ГБ можливий (batch 8–16, imgsz 640). Важчі речі (Large-моделі, довге навчання) робимо в Colab.

### Що робимо з `food_volume_estimation` (AlexGraikos)

Рішення (2026-11-14): **не запускаємо і не підключаємо цілком.** Він лежить у `_legacy/` як довідка. Потрібні фрагменти (depth→cloud, площина, SOR, об'єм, масштаб за тарілкою) **переписуємо** на numpy/Open3D у `ml/` з шапкою `Source/Status`. Таблиця «що звідки» є в `04-repo-structure.md`.

> Ліцензія: MIT (© 2019 Alexandros Graikos). Перенесення фрагментів дозволене, copyright-нотис зберігаємо в `ATTRIBUTION.md` і в шапках адаптованих файлів.

Чому не цілком: TF1 не живе в одному процесі з TF2/PyTorch, depth-модель не метрична, сегментатор має один клас «food». До того ж пряме використання не дає власного внеску.

### Що робимо з legacy `app/segm` (Calories-Estimator, YOLOv5 + U-Net)

- Логіку **варіанта A** (піксельна площа + ID-картка) відтворюємо коротко в `ml/src/foodest/baselines/` для порівняння. Сам legacy-код не розвиваємо.
- У новому backend нічого з `app/segm` не переноситься.

## 2. Backend: FastAPI, переписуємо з нуля — **погоджено**

Логіку legacy-backend дозволено повністю переробляти: беремо тільки те, що відповідає новому flow (auth з email-верифікацією, профіль, щоденник). Решту проєктуємо наново.

| Критерій | Flask (зараз) | FastAPI |
|---|---|---|
| Валідація запитів/відповідей | вручну (`if 'image' not in request.files`) | Pydantic-схеми |
| Документація API | немає | OpenAPI/Swagger автоматично (+ імпорт у Postman) |
| Важкі ML-запити | блокують воркер | `async` + пул потоків / фонові задачі |
| Авторизація | `get_current_user_id()` у кожному роуті | `Depends(current_user)` один раз |
| Завантаження моделей | на кожен запит | один раз у `lifespan` |
| Тести | немає | `TestClient` / `httpx` |

Обсяг невеликий: близько 15 endpoint'ів у legacy (auth 3, profile 4, food 9), у новому їх буде менше (див. контракт нижче).

### Структура backend

```
backend/
  pyproject.toml
  alembic.ini
  migrations/                 # Alembic: замість database/create.sql
  app/
    main.py                   # FastAPI(), lifespan: завантаження ML-конвеєра
    core/
      config.py               # pydantic-settings, усе з .env
      security.py             # JWT, bcrypt
      logging.py
    db/
      session.py              # SQLAlchemy 2.0 engine/session
      models/                 # User, Profile, FoodClass, Meal, MealItem, Analysis
    schemas/                  # Pydantic: auth, profile, meal, analysis
    api/
      deps.py                 # get_db, current_user
      v1/
        auth.py
        profile.py
        meals.py              # щоденник (today/week/month → один endpoint з ?from=&to=)
        analysis.py           # POST /analysis (фото → результат конвеєра)
        files.py              # віддача фото з перевіркою власника
    services/
      analysis_service.py     # виклик ml.pipeline, збереження артефактів
      nutrition_service.py
      email_service.py
      storage.py              # локальний диск зараз, S3/MinIO потім
  tests/
```

ML-конвеєр — **окремий пакет** `ml/` (див. `04-repo-structure.md`). Backend імпортує його як бібліотеку. Якщо GPU буде на іншій машині, той самий пакет загортається в окремий сервіс без змін у коді.

### Зміни API (чернетка контракту)

| Було | Стане |
|---|---|
| `POST /api/Calories`, `/api/recognize-food`, `/api/recognize-multiple-foods` | `POST /api/v1/analysis` (`multipart: image, reference?: plate\|card\|none, plate_diameter_cm?`) |
| `GET /api/food/today\|week\|month\|all` | `GET /api/v1/meals?from=&to=` |
| `GET /api/food/entry/{id}` | `GET /api/v1/meals/{id}` |
| `POST /api/food-entry` | `POST /api/v1/meals` (з `analysis_id`) |
| `GET /uploads/foods/{name}` (публічно) | `GET /api/v1/files/{id}` (тільки власник) |
| `/CalorieMe-V1/V2`, `/refresh` | **видалити** |

Відповідь `analysis` (ескіз):
```json
{
  "analysis_id": "uuid",
  "pipeline_version": "v2.0-depthanything-yolo11",
  "scale": {"method": "plate", "px_per_cm": 12.4, "confidence": 0.8},
  "items": [
    {"class": "rice", "confidence": 0.91, "volume_ml": 240, "density": 0.85,
     "mass_g": 204, "kcal": 266, "protein_g": 5.5, "fat_g": 0.6, "carbs_g": 57.4,
     "mask_url": "...", "volume_method": "elevation_map"}
  ],
  "totals": {"kcal": 266, "mass_g": 204},
  "artifacts": {"depth_url": "...", "overlay_url": "...", "pointcloud_url": "..."}
}
```

## 3. БД: зміни схеми (незалежно від СУБД)

- `meal_types` → перейменувати на **`food_classes`** (id, name_en, name_uk, usda_fdc_id, density, porosity_k, kcal_100g, protein_100g, fat_100g, carbs_100g). Одна таксономія замість трьох.
- Додати справжній `meal_type` (сніданок / обід / вечеря / перекус) як enum у `meals`.
- Нова таблиця **`analyses`**: user_id, photo, pipeline_version, параметри, сирий JSON-результат, час обробки. Це дає відтворюваність, і з неї ж беруться дані для розділу 5.
- `meal_items`: посилання на `food_class_id` і `analysis_item` (передбачене vs відкориговане користувачем). Так з'являється «безкоштовний» ground truth від користувачів.
- Міграції через Alembic, не через `DROP DATABASE`.

Вибір СУБД (MySQL vs PostgreSQL) винесено в `06-open-questions.md`. SQLAlchemy робить його дешевим.

## 4. Frontend

Зараз: React 19 + Create React App. CRA офіційно deprecated, тому перехід на **Vite** мінімальний і майже безболісний (той самий React-код). Питання «React чи щось інше» відкладаємо на кінець (`06-open-questions.md`). До того: винести `baseURL` в `.env`, адаптувати під новий API, додати візуалізацію depth/масок/3D (plotly або three.js).

## 5. Розширення (після основної роботи, за бажанням)

- Відео 3–5 с → MASt3R / Fast3R → мультиракурсна хмара.
- Генеративна добудова невидимої частини (TripoSR).
- Деплой: Docker Compose (backend + db + frontend); GPU-інференс на RunPod / Modal.
