# FoodEstimation

Оцінка калорійності страви за одним фото через визначення об'єму:
сегментація → класифікація → метрична глибина → 3D-геометрія → об'єм → маса → ккал / БЖВ.

**Власні навчені моделі в конвеєрі:** класифікатор **C3** (SigLIP 2 + навчена голова: 72.9% проти 62.6% zero-shot на реальних фото, R-013)
і поправка маси **E** (FPB: медіанна похибка 59.6 → 38.9%, R-015). Підсумок ML-частини: **[docs/11-ml-summary.md](docs/11-ml-summary.md)**; усі експерименти: [docs/research/](docs/research/README.md), ноутбуки 00–15.

| Папка | Що там |
|---|---|
| `docs/` | уся документація, план, рішення — почати з [docs/README.md](docs/README.md) |
| `ml/` | наш Python-пакет конвеєра (`foodest`) |
| `backend/` | FastAPI |
| `frontend/` | сайт: React + Vite |
| `mobile/` | мобільний застосунок: React Native (Expo) |
| `notebooks/` | ML-ноутбуки: прототипи, навчання, візуалізації |
| `eval/` | скрипти оцінки та результати (таблиці, графіки) |
| `data/` | датасети, харчові таблиці (не в git) |
| `models/` | ваги моделей (не в git) |
| `_legacy/` | стара версія системи — тільки для довідки та baseline A |

Запозичений код і ліцензії: [ATTRIBUTION.md](ATTRIBUTION.md).

## Запуск

Команди для **PowerShell** (Windows). Повна інструкція з мобілкою, тестами та типовими проблемами: **[docs/10-how-to-run.md](docs/10-how-to-run.md)**.

Потрібно: Python **3.11** ([інсталятор](https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe)), Node.js 20+, Docker Desktop; для аналізу фото — NVIDIA GPU.
Не в git (скопіювати окремо): `models/` (ваги C3, E, SAM), `.env`, за потреби `data/`.

| | Адреса |
|---|---|
| сайт (Docker) | http://localhost:3000 |
| сайт (з коду) | http://localhost:5173 |
| API + документація | http://localhost:8000/docs |
| MySQL | localhost:3307 (`foodest` / `foodest`) |

### Варіант 1. Усе в Docker

```powershell
copy .env.example .env               # один раз; вписати SECRET_KEY
docker compose up -d --build         # перший раз довго: образ бекенду ~13 ГБ
docker compose logs -f backend       # дочекатися "Uvicorn running", відкрити http://localhost:3000
docker compose down                  # зупинити (дані БД зберігаються)
```
Деталі: [docs/09-docker.md](docs/09-docker.md).

### Варіант 2. Без Docker (з коду, кожна частина окремо)

**0. Один раз: середовище й налаштування** (з кореня проєкту)
```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -U pip setuptools wheel
.venv\Scripts\pip install -r requirements.txt     # усе: torch (CUDA) + ml + backend
# або лише бекенд без ML:  .venv\Scripts\pip install -e backend   (і ML_ENABLED=false у .env)
copy .env.example .env                              # вписати SECRET_KEY
```

**1. База даних** (MySQL у Docker, лише вона)
```powershell
docker compose up -d db
```

**2. Бекенд** (окремий термінал)
```powershell
cd backend
..\.venv\Scripts\python -m alembic upgrade head
..\.venv\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**3. Сайт** (окремий термінал)
```powershell
cd frontend
npm install            # один раз
npm run dev            # http://localhost:5173 (/api проксується на :8000)
```

**4. Мобілка** (окремий термінал; спершу запусти емулятор)
```powershell
D:\Android\Sdk\emulator\emulator -avd Medium_Phone -memory 2048
cd mobile
npm install --legacy-peer-deps      # один раз
npm run dev:android                 # тунелі adb + відкриває EatSmart + Metro
```
Збірка APK і запуск на телефоні: [docs/10-how-to-run.md](docs/10-how-to-run.md#3-мобільний-застосунок-android).

**Аналіз одного фото з консолі** (без сервера):
```powershell
.venv\Scripts\python eval\smoke.py photo.jpg --plate 26
```

Ваги власних моделей: `models/classifier/siglip2_c3_head.npz` (C3, ноутбук 12) і `models/mass_correction/e_ridge_v1.json` (E, ноутбук 14). Попередні версії (C1, C2, C4) лежать поруч.
"# mahistr2026" 
