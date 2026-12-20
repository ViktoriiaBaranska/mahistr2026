# 01. Аудит поточного стану (2026-11-14)

> Після фази 0 увесь описаний тут код лежить у `_legacy/` (шляхи нижче наведені відносно старого розташування). `backend__` видалено, `/refresh` прибрано, USDA-ключ винесено в `.env`.

## 1. Що лежить у репозиторії

| Папка | Що це | Стан |
|---|---|---|
| `FoodCalorieEstimation/backend` | Flask API + 3 різні ML-підходи | робочий, але з критичними проблемами (див. §3) |
| `FoodCalorieEstimation/backend__` | стара копія backend (без `density.csv`, `metrics.py`, з константною густиною 1.38) | дублікат, видалити після підтвердження |
| `FoodCalorieEstimation/frontend` | React 19 + CRA (`react-scripts 5`) + Tailwind + ApexCharts | робочий |
| `food_volume_estimation` | клон `AlexGraikos/food_volume_estimation` (коміт `3b74d9e`), Python 3.6, TF 1.13, Keras 2.2.4 | запускається окремо, **не інтегрований** із backend |
| `database` | `create.sql`, `meal_types.sql` (MySQL) | схема без міграцій |
| `docs` | `До виправлення.docx` (рецензія), `3D_Calorie_Estimation_Pipeline_UA.docx` (цільова архітектура) | — |

Git є тільки всередині `food_volume_estimation` (remote на чужий GitHub). Корінь проєкту не під git.

## 2. Як система працює зараз: три окремі конвеєри

У backend співіснують **три незалежні ML-конвеєри** з **трьома різними таксономіями класів**. Саме через це в тексті роботи три різні описи архітектури (рецензія, блок А/2.4).

| # | Endpoint | Модулі | Моделі | Класи | Чий код |
|---|---|---|---|---|---|
| 1 | `POST /api/recognize-food` | `app/recognition/recognition.py` | `model.keras` (CNN класифікатор 224×224) | Food-101 (101 клас) + `nutrition101.csv` | ймовірно власний (`Food_Image_Recognition.ipynb`) — **треба підтвердити** |
| 2 | `POST /api/recognize-multiple-foods` | `app/recognition/recognition_segm.py` | `yolov8n.pt` (COCO, **не їжа!**) → кроп → `model.keras` | Food-101 | власна склейка |
| 3 | `POST /api/Calories` (**його викликає фронтенд**) | `app/segm/*` | YOLOv5 (`yolov5_best_2.pt`) + U-Net сегментатор (`cp2.h5`, 256×256) + детектор ID-картки на OpenCV | UEC-Food-100 (`category.txt`, `data.csv`, `density.csv`) | запозичено з чужого проєкту "Calories-Estimator" (у `Food_Model_Load.py` шлях `/mnt/.../college/gp/Calories-Estimator`), YOLOv5 скопійовано цілим репозиторієм |
| — | `food_volume_estimation_app.py` `/predict` (окремий сервер, порт 5000) | AlexGraikos | monovideo depth (TF1) + Mask R-CNN (matterport) + ellipse detection + point cloud | `db.xlsx` (density DB) | чужий код; локально змінено лише 3 рядки (назва аркуша xlsx, requirements) |

**Головний висновок:** конвеєр, яким реально користується застосунок (№3), **не використовує ні depth estimation, ні point cloud**. 3D-частина (AlexGraikos) існує тільки як окремий скрипт/ноутбук. Рецензент правий: «об'єм» у продукті — це піксельна площа.

## 3. Проблеми коду

### 3.1 Критичні (методологія / коректність)

1. **Формула «ваги» не має фізичного сенсу** (`app/segm/Test.py`, обидві версії):
   ```python
   Food_Size   = (pixels / ref_pixels) * id_card_height * id_card_width   # см² (площа)
   Reference_Volume = id_card_height * id_card_width * 0.1                # см³
   Food_Weight = Food_Size**3 * density / Reference_Volume                # (см²)³ / см³ = см³ ??
   ```
   Площа в кубі, поділена на «об'єм картки» — це емпіричний підгін, не об'єм. Висоти страви (Z) немає взагалі.
2. **Магічні константи масштабу** (`app/routes/food.py`): `ref_pixels = getIdCard(img) * 70`; якщо картку не знайдено, то `ref_pixels = h*w*6`. Ні 70, ні 6 ніде не обґрунтовані. При fallback результат по суті випадковий.
3. **Ймовірна помилка парсингу порції** (`CaloriesEstimation.py`): з рядка `"1 bowl (200 g)"` regex `\d+` бере **першу** цифру, тобто `1`, а не `200`. Калорійність множиться на вагу, поділену на 1 замість 200. Далі у відповіді вага ділиться на 10 (`weight / 10`): схоже на ручне «підкручування» під очікувані числа. Треба перевірити на прикладі.
4. **Розбіжність індексів класів**: V1 бере `categories[cat]`, V2 бере `categories.get(cat-1)`. Один із варіантів зсуває клас на 1.
5. **YOLOv8n у конвеєрі №2 натренований на COCO**: він детектує «bowl/pizza/sandwich», а не інгредієнти. Звідси й плутанина «YOLOv8n vs Mask R-CNN» у тексті.

### 3.2 Безпека

| Проблема | Де |
|---|---|
| `GET /refresh` виконує `sudo reboot` **без авторизації** | `app/segm/CalorieAPI.py` |
| `POST /CalorieMe-V1/V2` без авторизації, приймає довільний `img_link` (локальний шлях або URL, тобто SSRF/читання файлів) | `CalorieAPI.py`, `Food_Model_Load.read_image` |
| USDA API key у коді | `get_nutrition_data.py` |
| `.env` із паролем пошти лежить поруч із кодом, `.gitignore` його не виключає | `backend/.env` |
| БД: `root` без пароля, захардкоджено | `app/db/db.py` |
| Фото й аватари віддаються без авторизації за передбачуваним іменем (`avatar_<id>`) | `profile.py`, `food.py` |
| JWT у `localStorage`, `SECRET_KEY` має дефолт `'default-secret-key'` | frontend `api.js`, `config.py` |

### 3.3 Архітектура / продуктивність

- Моделі (`cp2.h5`) **завантажуються заново на кожен запит** (`Test.getFoodWeightV2`).
- YOLOv5 викликається через `os.system("python detect.py ...")`: окремий процес на кожен запит. Спільна папка `runs/detect` **видаляється** на початку кожного запиту, тож два одночасні запити зламають один одного.
- Скрізь захардкоджено `http://localhost:5000` / `:3000` (backend, email, frontend).
- Немає валідації вхідних даних (схем), немає міграцій БД, немає тестів, немає логування (лише `print`).
- `req.txt` неповний (немає flask, ultralytics, opencv, jwt, mysql-connector...), версії не зафіксовані.
- У `app/segm/yolov5/` лежить повна копія репозиторію Ultralytics YOLOv5 (з `.github`, туторіалами тощо).
- Великі бінарні файли всередині коду: `cp2.h5` (48 МБ), `yolov5_best_2.pt` (43 МБ), `model.keras`, ноутбук 4.7 МБ.

### 3.4 База даних (`database/create.sql`)

- Таблиця **`meal_types` насправді містить класи страв Food-101** (яблучний пиріг, баклава...), а не типи прийому їжі (сніданок/обід). Назва вводить в оману.
- `food_items.name` + `meal_type_id`: дублювання (назва і так визначається класом).
- `DECIMAL(5,2)` для `weights`/`proteins` дає максимум 999.99. Для грамів поки достатньо, але це впирається в межу.
- Не зберігаються результати ML: об'єм, густина, впевненість, версія моделі, маски. Через це неможливо відтворити чи проаналізувати результат пізніше, хоча для дисертації це потрібно.
- `users.token` (верифікація) без терміну дії.

### 3.5 food_volume_estimation (AlexGraikos)

- Стек 2019 року: Python 3.6, TF 1.13 (`K.eval`, `tf.get_default_graph`), Keras 2.2.4. **Несумісний** із сучасним backend (Python 3.11+/TF 2.x/PyTorch) в одному процесі.
- Depth-модель навчена без метричного масштабу (self-supervised monovideo). Масштаб відновлюється або через діаметр тарілки (ellipse detection), або через `gt_depth_scale = 0.35`, тобто константу «медіанна глибина 35 см».
- Сегментація: **один клас «food»** (класи UNIMIB агреговано), тобто класифікацію треба брати з іншого місця.
- Корисні для нас алгоритми (концептуально): `point_cloud_utils.py` (PCA-площина, SOR-фільтр, `pc_to_volume` через Delaunay), логіка масштабування за тарілкою, ellipse detector.
- Локальні зміни мінімальні (`git diff`: 3 файли, 13 рядків), тобто власного внеску в цю частину фактично немає.

## 4. Що з наявного можна вважати «своїм» (кандидати)

> Треба підтвердити з автором роботи.

- Класифікатор Food-101 (`Food_Image_Recognition.ipynb` → `model.keras`, `history_101class.log`): якщо тренували самі, це власний внесок.
- Збір `nutrition101.csv` з USDA (`get_nutrition_data.py`).
- Таблиця густин `density.csv`, `metrics.py` (MAE/MAPE/RVE).
- Склейка YOLO + класифікатор (`recognition_segm.py`), фільтр перекриттів боксів.
- Весь веб-застосунок: auth з email-верифікацією, профіль, щоденник харчування, статистика (frontend).
- Візуалізація point cloud (`api_volume_visualization.py`, interactive html).
