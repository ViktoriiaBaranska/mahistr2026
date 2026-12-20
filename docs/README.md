# FoodEstimation: документація

Система оцінки калорійності страв за фото через визначення об'єму (depth estimation + 3D-геометрія).

| Файл | Зміст |
|---|---|
| [01-audit-current-state.md](01-audit-current-state.md) | що є зараз: три конвеєри, баги, безпека, БД |
| [02-review-checklist.md](02-review-checklist.md) | зауваження рецензії → конкретні дії, план абляції |
| [03-target-architecture.md](03-target-architecture.md) | ML-конвеєр v2, FastAPI, схема БД, API |
| [04-repo-structure.md](04-repo-structure.md) | нова структура папок, план перенесення, git |
| [05-workflow-roadmap.md](05-workflow-roadmap.md) | як працюємо, фази з чекбоксами |
| [06-open-questions.md](06-open-questions.md) | відкриті питання та журнал рішень |
| [07-ml-pipeline.md](07-ml-pipeline.md) | реалізований ML-конвеєр: запуск, рішення, обмеження |
| [08-system-architecture.md](08-system-architecture.md) | архітектура системи: компоненти, потоки, конвеєр, БД, безпека (діаграми) |
| [09-docker.md](09-docker.md) | запуск усієї системи в Docker (MySQL + бекенд з GPU + сайт) |
| [11-ml-summary.md](11-ml-summary.md) | **підсумок ML-частини**: як працює модель, які моделі взяли й навчили, дані, метрики, усі експерименти, таблиця ноутбуків |
| [10-how-to-run.md](10-how-to-run.md) | **як усе запускати**: Docker, з коду, мобілка (емулятор / телефон), тести, ноутбуки |
| [research/](research/README.md) | журнал досліджень R-001…R-016, датасети, ідеї, протокол власних фото |

Вхідні документи лежать у [source/](source/): `До виправлення.docx` (рецензія), `3D_Calorie_Estimation_Pipeline_UA.docx` (технічна довідка).

**Поточний етап:** **1** — конвеєр працює від початку до кінця; чекаємо рішення Q10 (класи) і sanity check на зважених стравах. Далі етап 2 (FastAPI).
