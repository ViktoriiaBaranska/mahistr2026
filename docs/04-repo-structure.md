# 04. Структура папок

Статус: **погоджено й застосовано 2026-11-14** (з правками: окрема `notebooks/`, без `third_party/`).

## Структура

```
FoodEstimation/
├─ README.md
├─ ATTRIBUTION.md             # що запозичено, звідки, ліцензія, статус (own/modified/as-is/idea)
├─ .gitignore
│
├─ docs/                      # уся документація (.md)
│  ├─ README.md               # індекс
│  ├─ 01..06-*.md
│  └─ source/                 # вхідні .docx (рецензія, технічна довідка)
│
├─ ml/                        # НАШ Python-пакет конвеєра (pip install -e ml)
│  ├─ pyproject.toml
│  ├─ src/foodest/
│  │  ├─ segmentation/        # M1
│  │  ├─ depth/               # M2
│  │  ├─ scale/               # M3 (тарілка, ID-картка)
│  │  ├─ geometry/            # M4 (point cloud, площина)  ← фрагменти-ідеї з AlexGraikos
│  │  ├─ volume/              # M5                          ← фрагменти-ідеї з AlexGraikos
│  │  ├─ nutrition/           # M6
│  │  ├─ baselines/           # варіант A (піксельний) для порівняння
│  │  └─ pipeline.py
│  ├─ configs/                # variant_A.yaml, variant_C.yaml ...
│  └─ tests/
│
├─ notebooks/                 # ML-ноутбуки: прототипи, навчання, візуалізації
├─ eval/                      # скрипти оцінки + results/ (csv, png)
│
├─ backend/                   # FastAPI (нова реалізація з нуля)
├─ frontend/                  # React
│
├─ data/        (не в git)    # датасети, харчові таблиці
├─ models/      (не в git)    # ваги; models/README.md — звідки взяти + sha256
│
└─ _legacy/                    # стара система, як була (для довідки й baseline A)
   ├─ FoodCalorieEstimation/  # Flask backend + React frontend
   ├─ food_volume_estimation/ # клон AlexGraikos (власний .git, не в нашому git)
   └─ database/               # старі .sql
```

## Рішення щодо food_volume_estimation

`third_party/` не робимо. Репозиторій AlexGraikos лежить у `_legacy/` **лише як довідка**: запускати його ми не будемо (Py3.6/TF1). Потрібні фрагменти **переписуємо** в `ml/` з шапкою:

```python
"""Status: idea | modified
Source: AlexGraikos/food_volume_estimation (MIT), commit 3b74d9e, <file>:<func>
Changes: <що змінено>
"""
```

Кандидати на перенесення:

| Їхній файл / функція | Наш модуль | Що беремо |
|---|---|---|
| `point_cloud_utils.py: sor_filter` | `geometry/` | SOR-фільтр (або замінити на Open3D) |
| `point_cloud_utils.py: pca_plane_estimation, align_plane_with_axis` | `geometry/` | площина + вирівнювання (порівняти з RANSAC) |
| `point_cloud_utils.py: pc_to_volume` | `volume/` | об'єм опуклих об'єктів (Delaunay/alpha) |
| `volume_estimator.py: estimate_volume` (блок масштабування за тарілкою) | `scale/` | логіка «діаметр тарілки в 3D → коефіцієнт масштабу» |
| `ellipse_detection/` | `scale/` | детекція тарілки (або замінити на маску тарілки з сегментатора + `cv2.fitEllipse`, що простіше) |
| `depth_estimation/project.py: get_cloud` | `geometry/` | depth → point cloud через intrinsics (переписати на numpy, без `K.eval`) |

Коли все потрібне перенесено, `_legacy/food_volume_estimation` можна видалити (на диску ~350 МБ ваг + `.venv`).

## Що зроблено (фаза 0)

- [x] `backend__` видалено (дублікат, без унікальних файлів)
- [x] `FoodCalorieEstimation/`, `food_volume_estimation/`, `database/` → `_legacy/` без змін (legacy лишається запускабельною зі своїх папок)
- [x] `.docx` → `docs/source/`
- [x] створено `ml/ backend/ frontend/ notebooks/ eval/ data/ models/` з README
- [x] `.gitignore`, `README.md`, `ATTRIBUTION.md`
- [x] legacy: видалено `GET /refresh` (`sudo reboot`); USDA-ключ → `.env` (`USDA_API_KEY`), додано `.env.example`
- [x] `git init`, перший коміт

## Git

- Локально, **без remote**.
- Не в git: `data/`, `models/`, ваги (`*.h5 *.pt *.keras ...`), `.env`, `_legacy/food_volume_estimation/`, вендорний `yolov5/`, `.ipynb` та `.log` у legacy (файли лишаються на диску).
- Коміти маленькі, з префіксом: `docs:`, `ml:`, `backend:`, `frontend:`, `nb:`, `eval:`, `chore:`.
- Ноутбуки в `notebooks/` комітимо **з очищеними великими виходами**.

> Пам'ять Claude прив'язана до шляху кореня `FoodEstimation`, тому корінь не перейменовуємо.
