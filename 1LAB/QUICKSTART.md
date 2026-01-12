# Швидкий старт TravelerAPI

## Швидка установка

```bash
# 1. Клонуйте репозиторій (або скопіюйте файли)

# 2. Створіть віртуальне середовище
python -m venv venv

# 3. Активуйте віртуальне середовище
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# 4. Встановіть залежності
pip install -r requirements.txt

# 5. Створіть базу даних PostgreSQL
createdb traveler_db
# або через psql:
# CREATE DATABASE traveler_db;

# 6. Створіть файл .env з налаштуваннями:
# DATABASE_URL=postgresql://user:password@localhost:5432/traveler_db
# HOST=0.0.0.0
# PORT=8000

# 7. Створіть таблиці
python init_db.py
# або
psql -U user -d traveler_db -f schema.sql

# 8. Запустіть сервер
uvicorn app.main:app --reload
```

## Тестування API

### Через Swagger UI

Відкрийте браузер: http://localhost:8000/docs

### Через Hurl тести

```bash
# Оновіть URL у tests/variables.properties
# Запустіть тести:
hurl --test ./tests/ --variables-file ./tests/variables.properties
```

### Через curl

```bash
# Створити план
curl -X POST http://localhost:8000/api/travel-plans \
  -H "Content-Type: application/json" \
  -d '{"title": "Подорож по Європі", "budget": 2000}'

# Отримати план
curl http://localhost:8000/api/travel-plans/1

# Оновити план (з версією!)
curl -X PUT http://localhost:8000/api/travel-plans/1 \
  -H "Content-Type: application/json" \
  -d '{"title": "Новий заголовок", "version": 1}'

# Додати локацію
curl -X POST http://localhost:8000/api/travel-plans/1/locations \
  -H "Content-Type: application/json" \
  -d '{"name": "Paris", "budget": 500}'

# Оновити локацію (з версією плану!)
curl -X PUT "http://localhost:8000/api/locations/1?version=1" \
  -H "Content-Type: application/json" \
  -d '{"budget": 600}'
```

## Важливі моменти

1. **Завжди передавайте версію при оновленні плану** - інакше отримаєте 409 Conflict
2. **При оновленні локації можна передати версію плану** через query параметр `?version=X`
3. **Order локацій призначається автоматично**, якщо не вказано явно
4. **Версія збільшується автоматично** при кожному оновленні

## Типові помилки

### 409 Conflict

- **Причина**: Версія не співпадає (хтось інший вже оновив ресурс)
- **Рішення**: Отримайте актуальну версію через GET запит і повторіть оновлення

### 404 Not Found

- **Причина**: Ресурс не існує
- **Рішення**: Перевірте правильність ID

### 400 Bad Request

- **Причина**: Помилка валідації даних
- **Рішення**: Перевірте формат даних (наприклад, title не може бути порожнім)

## Перевірка роботи

```bash
# Health check
curl http://localhost:8000/health

# Має повернути: {"status": "healthy", "service": "TravelerAPI"}
```

