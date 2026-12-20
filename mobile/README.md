# mobile — EatSmart (React Native, Expo SDK 58)

Окремий мобільний застосунок поруч із сайтом (`frontend/`), той самий API v1.
Expo Router (`src/app/`), вкладки **Щоденник / Додати / Профіль**, камера та галерея (`expo-image-picker`), токен у `expo-secure-store`.

## Запуск
1. Backend має слухати мережу: `uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000`.
2. Адреса API:
   - **емулятор Android** — за замовчуванням `http://10.0.2.2:8000/api/v1`, нічого налаштовувати не треба;
   - **телефон у тій самій Wi-Fi** — створити `mobile/.env.local` з `EXPO_PUBLIC_API_URL=http://<IP-комп'ютера>:8000/api/v1`.
3. ```bash
   cd mobile
   npm install
   npx expo start            # QR-код для Expo Go на телефоні, або натиснути "a" для емулятора
   ```
4. Окремий APK (development build): `npx expo run:android` (Android SDK: `D:\Android\Sdk`).

> Емулятор на програмному рендерингу (`-gpu swiftshader_indirect`) дуже повільний і займає багато RAM. Не запускати разом із навчанням моделей. Найзручніше тестувати на реальному телефоні через Expo Go.

## Структура
```
src/app/_layout.jsx          корінь: AuthProvider + Stack.Protected (захищені екрани / вхід)
src/app/(tabs)/index.jsx     щоденник: день / 7 / 30 днів, ціль ккал, стовпчики по днях, список прийомів
src/app/(tabs)/add.jsx       фото (камера / галерея, з EXIF) → аналіз → виправлення класу й маси → збереження
src/app/(tabs)/profile.jsx   профіль, ІМТ, ціль ккал, типовий діаметр тарілки, вихід
src/app/meal/[id].jsx        прийом їжі: фото з розміткою, позиції, виправлення, видалення
src/app/login.jsx, register.jsx
src/lib/api.js               axios + fetch для multipart, токен, imageSource() із заголовком авторизації
src/lib/format.js            копія frontend/src/lib/format.js (тримати синхронно)
src/components/ui.jsx        Button, Field, Card, Macros, Progress, Segmented (кольори як на сайті)
```

## Перевірено
- `npx expo-doctor`: 20/20; `npx expo export --platform android`: бандл збирається.
- Емулятор (Android 17, Expo Go): застосунок запускається, екран входу відображається, адреса API правильна. Повний прохід екранів на емуляторі відкладено, бо емулятор заважав навчанню моделей.
