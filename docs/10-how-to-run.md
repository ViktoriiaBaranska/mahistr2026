# 10 · Як усе запускати

Шпаргалка з командами: Docker, локальний запуск з коду, мобільний застосунок, тести та ноутбуки.
Команди для **PowerShell** з кореня репозиторію (`D:\.Folder\.wrk\2025\vik\FoodEstimation`), якщо не сказано інше.

| Що | Порт / адреса |
|---|---|
| сайт у Docker | http://localhost:3000 |
| сайт з коду (Vite) | http://localhost:5173 |
| API (обидва варіанти) | http://localhost:8000, документація: http://localhost:8000/docs |
| MySQL | localhost:3307 (користувач / пароль `foodest`) |
| Metro (мобілка) | 8081 |

---

## 0. Один раз на новій машині

```powershell
# Python-середовище (одне для ml / backend / ноутбуків)
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt          # torch (CUDA 12.8) + ml + backend + інструменти ноутбуків
# точно ті самі версії, що в робочому середовищі: див. шапку requirements-lock.txt

# налаштування
copy .env.example .env            # вписати SECRET_KEY (будь-який довгий рядок); SMTP за бажанням

# сайт і мобілка
cd frontend; npm install; cd ..
cd mobile;   npm install --legacy-peer-deps; cd ..
```

**Ваги моделей**, які не зберігаються в git:
- **власні:** `models/classifier/siglip2_c3_head.npz` (ноутбук 12), `models/mass_correction/e_ridge_v1.json` (ноутбук 14);
- **SAM:** `models/sam/sam2.1_t.pt`;
- **Depth Pro, Grounding DINO, SigLIP 2** скачуються в кеш HuggingFace при першому аналізі. Для цього один раз потрібен інтернет і `HF_OFFLINE=false` у `.env`, потім можна повернути `true`.

---

## 1. Варіант А: усе в Docker (найпростіше)

Потрібен Docker Desktop (WSL2) і драйвер NVIDIA. Деталі: [09-docker.md](09-docker.md).

```powershell
docker compose up -d --build       # перший раз довго: образ бекенду ~13 ГБ
docker compose logs -f backend     # дочекатися "Uvicorn running" (моделі вантажаться ~30–60 с)
# відкрити http://localhost:3000

docker compose stop backend frontend   # звільнити пам'ять (~5 ГБ), база лишається
docker compose down                    # зупинити все (дані БД зберігаються)
```

Після змін у коді: `docker compose up -d --build backend` або `... frontend`.

---

## 2. Варіант Б: з коду (для розробки)

Три термінали.

```powershell
# 1) база
docker compose up -d db

# 2) бекенд (міграції + API з автоперезапуском при змінах коду)
.venv\Scripts\python -m alembic -c backend/alembic.ini upgrade head
.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --reload --host 0.0.0.0 --port 8000

# 3) сайт
cd frontend
npm run dev                        # http://localhost:5173, /api проксується на :8000
```

Корисне в `.env`:
- `REQUIRE_EMAIL_VERIFICATION=false`: реєстрація без листа (для тестів);
- `ML_ENABLED=false`: API без моделей (швидкий старт, аналіз фото недоступний);
- `ML_PRELOAD=true`: вантажити моделі одразу при старті, а не на першому фото.

**Комп'ютер без відеокарти NVIDIA** (Intel / AMD графіка): CUDA недоступна, моделі працюють на процесорі. Depth Pro там дуже повільний і вимагає багато RAM (помилка `DefaultCPUAllocator: not enough memory`). Тому є полегшений профіль:
```env
# .env
ML_CONFIG=ml/configs/cpu.yaml
HF_OFFLINE=false        # перший раз: скачати Depth Anything V2 Small (~100 МБ)
```
Профіль: `device: cpu`, `depth_model: small`, `max_side: 640`. На i7 / Ryzen ~12–40 с на фото, ~3.5 ГБ RAM. Точність маси нижча: DAv2 Small «сплющує» рельєф (R-002). Для показу інтерфейсу підходить, для замірів у звіті потрібен GPU і `default.yaml`.
Перевірка GPU: `nvidia-smi` (немає = немає NVIDIA або драйвера) і `.venv\Scripts\python -c "import torch; print(torch.cuda.is_available())"`.

Не запускай бекенд з коду і бекенд у Docker одночасно: обидва займають порт 8000.

---

## 3. Мобільний застосунок (Android)

Бекенд має працювати: Docker (варіант А) або з коду (варіант Б), різниці немає.

### 3.1 Перший раз: зібрати debug-APK
Потрібні Android SDK (`D:\Android\Sdk`), JDK 17, а на Windows ще:
- довгі шляхи (PowerShell **від адміністратора**, один раз):
  `Set-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name LongPathsEnabled -Value 1`;
- ninja ≥ 1.12 у `D:\Android\Sdk\cmake\3.22.1\bin`. Вже замінено, стара версія лежить у `ninja-1.10.2.exe.bak`.

```powershell
cd mobile\android
.\gradlew.bat app:assembleDebug -x lint -x test --max-workers=2 -PreactNativeArchitectures=x86_64 -PreactNativeDevServerPort=8081
.\gradlew.bat --stop               # звільнити пам'ять після збірки
# APK: mobile\android\app\build\outputs\apk\debug\app-debug.apk
```
Альтернатива одною командою (збирає, ставить і запускає): `cd mobile; npx expo run:android`.
Якщо папки `mobile\android` ще немає, спершу виконай саме цю команду: вона її створить.

Перезбирати APK треба лише після додавання бібліотек з нативним кодом або зміни плагінів у `app.json`. Зміни в JS не потребують перезбирання.

### 3.2 Щоразу: запуск на емуляторі
```powershell
# 1) емулятор (обмеження пам'яті — щоб не з'їв усю RAM)
D:\Android\Sdk\emulator\emulator -avd Medium_Phone -memory 2048 -no-snapshot-save -no-boot-anim

# 2) після завантаження емулятора: поставити APK (лише якщо його ще немає або перезібрано)
D:\Android\Sdk\platform-tools\adb install -r mobile\android\app\build\outputs\apk\debug\app-debug.apk

# 3) тунелі емулятор -> комп'ютер (скидаються після кожного перезапуску емулятора!)
D:\Android\Sdk\platform-tools\adb reverse tcp:8081 tcp:8081
D:\Android\Sdk\platform-tools\adb reverse tcp:8000 tcp:8000

# 4) Metro (сервер JS-коду)
cd mobile
npx expo start --dev-client        # потім "a" або відкрити EatSmart на емуляторі
```

Адреса API береться з `mobile\.env.local`:
```
EXPO_PUBLIC_API_URL=http://localhost:8000/api/v1
```
Адреса `10.0.2.2`, стандартна для емулятора, на цій машині не працює, тому всі запити йдуть через `adb reverse`. Після зміни `.env.local` перезапусти Metro з очищенням кешу: `npx expo start --dev-client -c`.

**Фото в галерею емулятора:** перетягнути файл у вікно емулятора або
```powershell
D:\Android\Sdk\platform-tools\adb push data\test_photos\fpb\images\plov_average_0.jpg /sdcard/Pictures/EatSmart/
```

### 3.3 Справжній телефон
- **USB** (увімкнути «Налагодження USB»): ті самі кроки 2–4, `adb` побачить телефон замість емулятора.
- **Wi-Fi** (без кабелю):
  1. у `mobile\.env.local` вказати IP комп'ютера в мережі: `EXPO_PUBLIC_API_URL=http://192.168.x.x:8000/api/v1`;
  2. бекенд запустити з `--host 0.0.0.0` (у Docker так уже налаштовано) і дозволити порт 8000 у брандмауері Windows.

### 3.4 Часті проблеми
| Симптом | Причина → що робити |
|---|---|
| червоний екран «Unable to load script» | Metro не запущений, або немає `adb reverse tcp:8081`, або висить старий Metro на іншому порту. Закрити зайві `node`, повторити кроки 3–4 |
| «Сервер недоступний (…:8000…)» | немає `adb reverse tcp:8000`, бекенд не запущений або неправильний `.env.local` |
| «Unsupported FormDataPart implementation» | старий код до коміту `c53bac9`: оновити (фото тепер відправляються через axios) |
| збірка APK: `Filename longer than 260 characters` | не ввімкнено LongPathsEnabled або стара ninja (див. 3.1) |

---

## 4. Тести та перевірки

```powershell
cd ml;      ..\.venv\Scripts\python -m pytest -q; cd ..        # 20 тестів конвеєра (геометрія, ємності, маски)
cd backend; ..\.venv\Scripts\python -m pytest -q; cd ..        # 8 тестів API (SQLite, без моделей)
cd frontend; npm run build; cd ..                              # збірка сайту
cd mobile;  npx expo-doctor; npx expo export --platform android; cd ..   # перевірка мобілки

# Postman-колекція (17 запитів): бекенд має бути запущений з REQUIRE_EMAIL_VERIFICATION=false
postman collection run backend/postman/foodest.postman_collection.json -e backend/postman/local.postman_environment.json

# аналіз одного фото з консолі
.venv\Scripts\python eval/smoke.py data\test_photos\fpb\images\plov_average_0.jpg --plate 26
```

## 5. Ноутбуки з експериментами

```powershell
# відкрити .ipynb у VS Code і вибрати ядро .venv (Python 3.11)
# перевиконати ноутбук із консолі (результат зберігається в сам файл):
.venv\Scripts\python notebooks/_build/run_nb.py notebooks/12_classifier_c3_fpb.ipynb
```
Ноутбуки 11–15 генеруються скриптами `notebooks/_build/build_NN.py`. Кеші глибини та масок лежать в `eval/runs/cache/`: якщо їх видалити, обчислення займе години. Опис кожного експерименту: [research/README.md](research/README.md).
