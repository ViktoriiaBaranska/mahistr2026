# frontend — React + Vite + Tailwind

Клієнт EatSmart: аналіз фото, щоденник харчування, профіль. Legacy-версія (CRA): `_legacy/FoodCalorieEstimation/frontend`.

## Запуск
```bash
cd frontend
npm install
npm run dev          # http://localhost:5173 (запити /api проксіюються на http://localhost:8000)
npm run build        # -> dist/
```
Backend має бути запущений (див. `backend/README.md`). Для роботи без GPU: `ML_ENABLED=false`, тоді аналіз фото недоступний, решта працює.

## Сторінки
| Шлях | Що |
|---|---|
| `/` | головна |
| `/login`, `/register`, `/verify/:token` | авторизація |
| `/add` | **аналіз фото**: фото / камера, діаметр тарілки, результат (маски / глибина / фото), виправлення класу та ваги, збереження |
| `/meals` | щоденник: день / 7 / 30 днів, прогрес до цілі ккал, графік по днях |
| `/meals/:id` | прийом їжі: деталі, виправлення позицій, видалення |
| `/profile` | профіль, ІМТ, ціль ккал (підказка за Міффліном–Сан Жеором), **типовий діаметр тарілки**, аватар |

## Структура
```
src/
  api/client.js        axios (Bearer-токен, 401 -> /login), errorMessage()
  api/index.js         виклики API v1
  lib/auth.jsx         AuthProvider, RequireAuth
  lib/format.js        форматування, дати (місцевий час), нутрієнти
  hooks/useAuthImage   завантаження захищених зображень (blob)
  components/ui        Button, Input, Select, Card, Alert, Macros, Progress, Empty
  components/Layout    верхнє меню + нижня панель на мобільному
  components/FoodClassPicker  пошук класу страви (UA/EN)
  pages/*
```
Дизайн: фірмовий колір `#8E3E63` (з legacy), нейтральний фон, картки, кольорові бейджі БЖВ.
