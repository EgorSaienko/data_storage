# K6 Performance Testing для TravelerAPI

Тестування продуктивності API за допомогою k6.

## Структура

```
├── tests/              # K6 тести
├── config/             # Конфігурація endpoints
├── utils/              # Генератори даних та API client
├── api-source/         # Оригінальний код API (FastAPI + PostgreSQL)
├── simple-api/         # Простий API для тестів (Node.js)
├── 112233/             # Симуляція виводу тестів
└── reports/            # Звіти
```

## Запуск

```bash
# 1. Встановити k6
# https://grafana.com/docs/k6/latest/get-started/installation/

# 2. Запустити API
cd simple-api && npm install && node server.js

# 3. Запустити тест
k6 run tests/smoke-test.js
```

## Тести

| Тест                      | Опис             |
| ------------------------- | ---------------- |
| smoke-test.js             | Базова перевірка |
| load-test-example.js      | Навантажувальне  |
| stress-test-example.js    | Стрес-тестування |
| spike-test-example.js     | Сплески          |
| endurance-test-example.js | Витривалість     |

## Ключові механізми API

- **Optimistic Locking** - поле `version` в TravelPlan
- **Pessimistic Locking** - `SELECT FOR UPDATE` для локацій
- **Parent-Level Versioning** - версія плану при зміні локацій
