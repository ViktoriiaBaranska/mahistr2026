# Журнал досліджень

Тут фіксуються всі експерименти: питання → метод → дані → результат → висновок → що змінили в коді.
Ці записи стануть основою розділів «Експерименти» та «Результати» звіту.

**Правила**
- Кожне дослідження має ID `R-NNN`, ноутбук або тест, який його відтворює, і файли результатів у `eval/results/`.
- Ручних чисел у звіті немає: усе береться з `eval/results/*.csv|png`.
- Невдалі варіанти теж записуємо, бо це аргументи на захисті («чому не X»).

| ID | Тема | Відтворення | Статус |
|---|---|---|---|
| [R-001](R-001-geometry-synthetic.md) | Коректність геометрії й об'єму на синтетичній сцені | `ml/tests/test_geometry.py` | ✅ |
| [R-002](R-002-depth-models.md) | Вибір моделі глибини (Depth Pro vs Depth Anything V2) | `notebooks/02_depth_models_nutrition5k.ipynb` | ✅ |
| [R-003](R-003-mass-nutrition5k.md) | Точність маси/калорій на Nutrition5k, політики масштабу | `notebooks/03_mass_eval_nutrition5k.ipynb` | ✅ |
| [R-004](R-004-classification.md) | Класифікація: Food-101 vs zero-shot SigLIP 2 (варіант B) | `eval/smoke.py`, ноутбук 03 | ✅ |
| [R-005](R-005-ecustfd.md) | Об'єм цілих продуктів (ECUSTFD): тарілка vs монета | `notebooks/04_volume_ecustfd.ipynb` | ✅ |
| [R-006](R-006-classifier-dataset.md) | Датасет для власного класифікатора (Food-101 + вирізи FoodSeg103) | `notebooks/05_classifier_dataset.ipynb` | ✅ |
| [R-007](R-007-classifier-linear-probe.md) | Класифікатор: zero-shot (B) vs linear probe на SigLIP 2 (C1) | `notebooks/06_classifier_baseline_and_linear_probe.ipynb` | ✅ |
| [R-008](R-008-classifier-finetune.md) | Класифікатор: повне донавчання ConvNeXt-T (C2), 24 хв на RTX 3050 | `notebooks/07_classifier_finetune.ipynb` | ✅ |
| [R-009](R-009-classifier-choice.md) | Порівняння класифікаторів, гібрид, вибір для конвеєра | `notebooks/08_classifier_comparison.ipynb` | ✅ |
| [R-010](R-010-real-photos-fpb.md) | «Як реальні фото»: Food Portion Benchmark — класифікація з точним класом і маса; **вибір: zero-shot** | `notebooks/09_real_photos_fpb.ipynb` | ✅ |
| [R-011](R-011-stock-photos.md) | Стокові фото: моделі глибини та опорні площини | `notebooks/10_stock_photos_depth_and_planes.ipynb` | ✅ |
| [R-012](R-012-relief-guard.md) | Запобіжник рельєфу: типова товщина страви (пласкі / вивернуті рельєфи) | `notebooks/11_relief_guard_thickness_prior.ipynb` | ✅ |
| [R-013](R-013-classifier-c3.md) | Класифікатор C3: голова від zero-shot + FPB train; **72.9% vs 62.6% zero-shot на реальних фото → у продукті** | `notebooks/12_classifier_c3_fpb.ipynb` | ✅ |
| [R-014](R-014-mask-dedupe.md) | Зайві маски «їжі» (миска, стінка): нові правила відсіювання; FPB MAPE 117→92% | `notebooks/13_mask_dedupe.ipynb` | ✅ |
| [R-015](R-015-mass-correction.md) | Варіант E: навчена поправка маси (ridge), лише без відомого діаметра; FPB medAPE 59.6→38.9% | `notebooks/14_mass_correction_e.ipynb` | ✅ |
| [R-016](R-016-classifier-c4.md) | Класифікатор C4: донавчання SigLIP 2 (4 блоки, 8 хв): R-006 +2.8 п.п., на реальних фото = C3 → у продукті лишається C3 | `notebooks/15_classifier_c4_finetune.ipynb` | ✅ |
| — | Покроковий розбір конвеєра (для демонстрації) | `notebooks/01_pipeline_walkthrough.ipynb` | ✅ |
| — | Наскрізна перевірка: фото в UI → API → конвеєр → щоденник (рис: 98%, 456 мл, 364 г, 15.6 с) | Playwright, `docs/05` етап 3 | ✅ |

Інше:
- [datasets.md](datasets.md): знайдені датасети, що вибрано і чому
- [ideas.md](ideas.md): ідеї на майбутнє (варіанти C, D тощо)
