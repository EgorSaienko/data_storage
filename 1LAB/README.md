# TravelerAPI - Лабораторна робота 1

REST API для планування подорожей з підтримкою конкурентного доступу та optimistic locking.

## Технології

- **Python 3.11+**
- **FastAPI** - сучасний веб-фреймворк для створення REST API
- **SQLAlchemy** - ORM для роботи з PostgreSQL
- **PostgreSQL** - реляційна база даних
- **Pydantic** - валідація даних

## Структура проекту

```
.
├── app/
│   ├── __init__.py
│   ├── main.py              # Точка входу FastAPI додатку
│   ├── config.py            # Конфігурація (база даних, налаштування)
│   ├── database.py          # Підключення до БД та сесії
│   ├── models.py            # SQLAlchemy моделі (TravelPlan, Location)
│   ├── schemas.py           # Pydantic схеми для валідації
│   ├── crud.py              # CRUD операції з optimistic locking
│   └── routers/
│       ├── __init__.py
│       ├── travel_plans.py  # Endpoints для планів подорожей
│       └── locations.py     # Endpoints для локацій
├── docs/
│   └── traveler_api.json    # Swagger/OpenAPI документація
├── tests/
│   ├── variables.properties # Змінні для Hurl тестів
│   └── *.hurl               # Тестові сценарії
├── schema.sql               # SQL схема бази даних
├── requirements.txt         # Python залежності
└── README.md               # Документація проекту
```

## Встановлення та запуск

1. **Встановіть PostgreSQL** та створіть базу даних:

```sql
CREATE DATABASE traveler_db;
```

2. **Встановіть залежності**:

```bash
pip install -r requirements.txt
```

3. **Налаштуйте змінні оточення**:

```bash
cp .env.example .env
# Відредагуйте .env файл з вашими налаштуваннями БД
```

4. **Створіть таблиці** (один з варіантів):

```bash
# Варіант 1: Використання SQL скрипту
psql -U user -d traveler_db -f schema.sql

# Варіант 2: Використання Python скрипту (автоматично створює таблиці через SQLAlchemy)
python init_db.py
```

5. **Запустіть сервер**:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API буде доступне за адресою: http://localhost:8000
Документація Swagger: http://localhost:8000/docs

## Рішення проблем конкурентного доступу

Детальний опис рішень з прикладами коду дивіться у файлі [SOLUTIONS.md](SOLUTIONS.md).

### Проблема 1: Concurrent Plan Updates

Використовується **optimistic locking** через поле `version`:

- При читанні плану повертається поточна версія
- При оновленні перевіряється, що версія не змінилась
- Якщо версія змінилась (конфлікт) - повертається 409 Conflict

### Проблема 2: Sequential Location Addition

Автоматичне впорядкування через **SELECT MAX(order) + 1** в транзакції:

- Використовується SELECT FOR UPDATE для блокування рядків
- Гарантується унікальність порядку локацій

### Проблема 3: Concurrent Location Updates

Для локацій використовується **parent-level versioning**:

- Версія зберігається на рівні TravelPlan
- При оновленні локації перевіряється версія батьківського плану
- Це забезпечує консистентність даних

## Тестування

Запуск Hurl тестів:

```bash
hurl --test ./tests/ --variables-file ./tests/variables.properties
```

## API Endpoints

- `GET /api/travel-plans` - Список планів подорожей
- `POST /api/travel-plans` - Створити новий план
- `GET /api/travel-plans/{id}` - Отримати план з локаціями
- `PUT /api/travel-plans/{id}` - Оновити план (з перевіркою версії)
- `DELETE /api/travel-plans/{id}` - Видалити план
- `POST /api/travel-plans/{id}/locations` - Додати локацію
- `PUT /api/locations/{id}` - Оновити локацію
- `DELETE /api/locations/{id}` - Видалити локацію

## Автор

Проект створено з використанням AI-асистента для автоматизації розробки.
