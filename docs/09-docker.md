# 09 · Запуск у Docker

Уся система однією командою: MySQL, бекенд з ML-конвеєром на GPU і сайт.

```bash
docker compose up -d --build        # перший раз ~15–30 хв (образ бекенду з PyTorch CUDA ~3 ГБ)
# сайт:  http://localhost:3000
# API:   http://localhost:8000/docs
docker compose logs -f backend      # чекати "ML pipeline ready" (~30–60 с після старту)
docker compose down                 # зупинити (дані БД лишаються в томі db_data)
```

Для розробки, як і раніше, у Docker лише база: `docker compose up -d db`, а бекенд і фронтенд запускаються з коду (`backend/README.md`, `frontend/README.md`).
Бекенд у Docker і локальний бекенд займають один порт 8000, тож одночасно запускати їх не можна.

## Сервіси
| Сервіс | Образ | Порт | Що всередині |
|---|---|---|---|
| `db` | `mysql:8.4` | 3307 | дані в томі `db_data` |
| `backend` | `backend/Dockerfile` (контекст — корінь репозиторію) | 8000 | Python 3.11, PyTorch cu128, пакет `ml/` (`foodest`), FastAPI; при старті `alembic upgrade head` і завантаження моделей (`ML_PRELOAD=true`) |
| `frontend` | `frontend/Dockerfile` | 3000 | збірка Vite → nginx; `/api` проксується на `backend:8000` (`frontend/nginx.conf`) |
| `adminer` | профіль `tools` | 8081 | `docker compose --profile tools up -d adminer` |

## Що підключається з диска (не вшито в образ)
| Том | У контейнері | Навіщо |
|---|---|---|
| `./models` (тільки читання) | `/app/models` | власні ваги: `classifier/siglip2_c3_head.npz` (C3), `mass_correction/e_ridge_v1.json` (E), `sam/sam2.1_t.pt` |
| `${HF_CACHE}` (за замовчуванням `~/.cache/huggingface`) | `/root/.cache/huggingface` | Depth Pro, Grounding DINO, SigLIP 2: ~3 ГБ, уже скачані на цій машині |
| `./data/uploads` | `/app/data/uploads` | фото й результати аналізів, ті самі, що й при локальному запуску |

`HF_OFFLINE=true`: моделі беруться лише з кешу. На новій машині кеш треба один раз заповнити: локальний запуск або `HF_OFFLINE=false docker compose up backend`.

## Вимоги
- Docker Desktop з бекендом WSL2 і драйвер NVIDIA. Перевірка: `docker run --rm --gpus all nvidia/cuda:12.8.0-base-ubuntu24.04 nvidia-smi`.
- Пам'ять Docker (WSL) ≥ 6 ГБ: моделі займають ~4–5 ГБ RAM при старті.
- Без GPU можна зібрати CPU-образ (`--build-arg TORCH_INDEX=https://download.pytorch.org/whl/cpu`) і прибрати блок `deploy` у `docker-compose.yml`. Аналіз тоді займе кілька хвилин на фото.

## Налаштування
Змінні беруться з `.env` (шаблон `.env.example`). Для Docker перевизначаються:
- `DATABASE_URL`: хост `db` замість `localhost:3307`;
- `FRONTEND_URL`: `http://localhost:3000`, використовується для посилань у листах підтвердження;
- `CORS_ORIGINS`;
- порти: `BACKEND_PORT`, `FRONTEND_PORT`.

Мобільний застосунок працює з бекендом у Docker так само: `adb reverse tcp:8000 tcp:8000` і `mobile/.env.local`.
