# Attribution

Статуси: **own** — написано нами · **modified** — взято й змінено (що саме — вказано) · **as-is** — використано без змін · **idea** — переписано з нуля за ідеєю/алгоритмом.

## Код (`ml/src/foodest`)

| Модуль | Статус | Джерело / що змінено |
|---|---|---|
| `geometry/pointcloud.py` `backproject`, `sor_filter` | idea | AlexGraikos `depth_estimation/project.py:get_cloud`, `point_cloud_utils.py:sor_filter` — переписано на numpy, SOR з фіксованим k |
| `geometry/plane.py` `align_to_plane` | idea | AlexGraikos `point_cloud_utils.py:align_plane_with_axis` — формула Родрігеса |
| `geometry/plane.py` RANSAC, `support_ring_mask` | own | у оригіналі площина — PCA по точках самої їжі + «relaxation»-зсув |
| `geometry/container.py` (площина борту, тарілка/миска, параболоїд) | own | ідея параболоїда — `docs/source/3D_Calorie_Estimation_Pipeline_UA.docx` |
| `scale/` | idea + own | ідея «діаметр тарілки → масштаб» — AlexGraikos `volume_estimator.py`; вимір по борту в площині, політика масштабу — own |
| `volume/elevation_grid` | own | |
| `volume/delaunay_alpha` | modified | AlexGraikos `point_cloud_utils.py:pc_to_volume` — векторизовано, alpha в метрах; на синтетиці рівноцінний `elevation_grid` (R-001) |
| `segmentation/` | own (обгортка) | фільтрація, дедуплікація, «весь обід» |
| `classification/`, `depth/` | own (обгортки) | |
| `nutrition/food101.csv` | own (дані) | наближені типові значення на 100 г готової страви + густини; замінюють хибний legacy `nutrition101.csv` |
| `baselines/` | as-is (перенесено) | формула legacy `Test.py` (походить з «Calories-Estimator») — тільки для порівняння |

## Моделі та бібліотеки

| Що | Ліцензія | Роль |
|---|---|---|
| [AlexGraikos/food_volume_estimation](https://github.com/AlexGraikos/food_volume_estimation) `3b74d9e` | MIT, © 2019 Alexandros Graikos | джерело ідей (див. вище); сам код не використовується |
| Apple Depth Pro (`apple/DepthPro-hf`) | Apple ML Research licence (`apple-amlr`, **некомерційна**) | M2 глибина (за замовчуванням) |
| Depth Anything V2 Metric Indoor | Small: Apache-2.0; Base/Large: CC-BY-NC-4.0 | M2 альтернатива |
| Grounding DINO tiny (`IDEA-Research/grounding-dino-tiny`) | Apache-2.0 | M1 детекція |
| SAM 2.1 tiny (Meta) через Ultralytics | Apache-2.0 (ваги) / AGPL-3.0 (ultralytics) | M1 маски |
| `nateraw/food` (ViT, Food-101) | Apache-2.0 | M1 класифікація (тимчасово) |
| HF transformers, PyTorch, numpy, scipy, OpenCV | Apache-2.0 / BSD | |

> ⚠️ Depth Pro і DAv2-Base/Large — некомерційні ліцензії: для дипломної роботи ок, для комерційного продукту — замінити.

## Legacy (`_legacy/`)

| Компонент | Походження |
|---|---|
| `_legacy/FoodCalorieEstimation/backend/app/segm/*` (YOLOv5 + U-Net, ID-картка, `category.txt`, `data.csv`) | запозичено з проєкту «Calories-Estimator» (третя сторона) |
| `.../app/segm/yolov5/` | Ultralytics YOLOv5 (AGPL-3.0), повна копія |
| `.../app/recognition/*`, `model.keras` | own (класифікатор Food-101 тренувався самостійно) |
| `.../app/routes`, `utils`, `frontend/` | own |
| `_legacy/food_volume_estimation/` | клон AlexGraikos (MIT), локальні правки мінімальні |
| `notebooks/_old/*` | копії ноутбуків AlexGraikos (MIT) |
