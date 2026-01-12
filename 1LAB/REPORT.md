# Звіт з лабораторної роботи 1: TravelerAPI

## 1. Посилання на Git репозиторій

[Вкажіть посилання на ваш репозиторій після завантаження коду]

## 2. Короткий опис засобів реалізації проекту

### Технологічний стек:

- **Python 3.11+** - мова програмування
- **FastAPI** - сучасний веб-фреймворк для створення REST API з автоматичною генерацією Swagger документації
- **SQLAlchemy 2.0** - ORM для роботи з PostgreSQL, забезпечує типобезпеку та захист від SQL injection
- **PostgreSQL** - реляційна база даних для зберігання даних
- **Pydantic** - валідація та серіалізація даних
- **Uvicorn** - ASGI сервер для запуску FastAPI додатку
- **Hurl** - інструмент для тестування HTTP запитів

### Чому саме ці інструменти?

- **FastAPI** обрано через високу продуктивність, автоматичну генерацію документації та вбудовану валідацію
- **SQLAlchemy** забезпечує захист від SQL injection через параметризовані запити
- **PostgreSQL** - надійна реляційна БД з підтримкою транзакцій та обмежень цілісності
- Всі інструменти добре інтегровані та широко використовуються в індустрії

## 3. Опис структури проекту

```
.
├── app/                          # Основний код додатку
│   ├── __init__.py              # Ініціалізація пакету
│   ├── main.py                  # Точка входу FastAPI додатку, налаштування middleware
│   ├── config.py                # Конфігурація (зчитування змінних оточення)
│   ├── database.py              # Підключення до БД, створення сесій
│   ├── models.py                # SQLAlchemy моделі (TravelPlan, Location)
│   ├── schemas.py               # Pydantic схеми для валідації вхідних/вихідних даних
│   ├── crud.py                  # CRUD операції з реалізацією optimistic locking
│   └── routers/                 # HTTP endpoints
│       ├── __init__.py
│       ├── travel_plans.py     # Endpoints для планів подорожей
│       └── locations.py        # Endpoints для локацій
├── docs/                        # Документація
│   ├── traveler_api.json       # OpenAPI/Swagger документація
│   └── schema.mermaid          # Діаграма схеми БД
├── tests/                       # Тести
│   ├── variables.properties    # Змінні для Hurl тестів (URL сервера)
│   ├── 01_travel_plans.hurl    # Тести для планів подорожей
│   ├── 02_locations.hurl       # Тести для локацій
│   ├── 03_concurrent_updates.hurl  # Тести конкурентних оновлень
│   └── 04_health_check.hurl    # Тест health check
├── schema.sql                   # SQL скрипт для створення таблиць
├── init_db.py                   # Python скрипт для ініціалізації БД
├── requirements.txt             # Python залежності
├── README.md                    # Основна документація проекту
├── SOLUTIONS.md                 # Детальний опис рішень проблем конкурентного доступу
└── REPORT.md                    # Цей файл - звіт з роботи
```

## 4. Скріншот результатів запуску тестів

[Додайте скріншот після запуску тестів командою:

````bash
hurl --test ./tests/ --variables-file ./tests/variables.properties
```]

## 5. Відповіді на питання із прикладами коду

### Проблема 1: Concurrent Plan Updates

**Як вирішено:** Використано optimistic locking через поле `version` в таблиці `travel_plans`.

**Код рішення:**

```python
# app/crud.py
def update_travel_plan(db: Session, plan_id: int, plan_update: schemas.TravelPlanUpdate):
    db_plan = get_travel_plan(db, plan_id)
    if not db_plan:
        raise NotFoundError(f"Travel plan with id {plan_id} not found")

    # Перевірка версії для optimistic locking
    if db_plan.version != plan_update.version:
        raise ConflictError(
            f"Version conflict: expected version {plan_update.version}, "
            f"but current version is {db_plan.version}"
        )

    # Оновлення полів
    update_data = plan_update.model_dump(exclude_unset=True, exclude={'version'})
    for field, value in update_data.items():
        setattr(db_plan, field, value)

    # Збільшуємо версію
    db_plan.version += 1

    db.commit()
    db.refresh(db_plan)
    return db_plan
````

**Як працює:**

1. Користувач читає план і отримує `version=1`
2. Користувач відправляє PUT запит з `version=1`
3. Сервер перевіряє: якщо поточна версія в БД != 1 → конфлікт (409)
4. Якщо версія співпадає → оновлення виконується, version збільшується

**Приклад конфлікту:**

```bash
# User A: GET /api/travel-plans/1 → version=1, budget=2000
# User B: GET /api/travel-plans/1 → version=1, budget=2000
# User A: PUT /api/travel-plans/1 {"budget": 2500, "version": 1} → успіх, version=2
# User B: PUT /api/travel-plans/1 {"title": "New", "version": 1} → 409 Conflict
```

---

### Проблема 2: Sequential Location Addition

**Як вирішено:** Автоматичне впорядкування з використанням `SELECT FOR UPDATE` для блокування рядків під час визначення наступного порядкового номера.

**Код рішення:**

```python
# app/crud.py
def get_max_order(db: Session, plan_id: int) -> int:
    """Отримати максимальний порядок з блокуванням рядків"""
    result = db.execute(
        select(func.coalesce(func.max(models.Location.order), 0))
        .where(models.Location.travel_plan_id == plan_id)
        .with_for_update()  # Блокуємо рядки до завершення транзакції
    )
    return result.scalar() or 0

def create_location(db: Session, plan_id: int, location: schemas.LocationCreate):
    # Автоматичне впорядкування
    if location.order is None:
        max_order = get_max_order(db, plan_id)  # SELECT FOR UPDATE
        order = max_order + 1
    else:
        order = location.order

    db_location = models.Location(
        travel_plan_id=plan_id,
        name=location.name,
        order=order
    )

    db.add(db_location)
    db.commit()
    return db_location
```

**Як працює:**

1. `SELECT FOR UPDATE` блокує відповідні рядки до завершення транзакції
2. Інші транзакції, які намагаються прочитати ці рядки, чекають
3. Це гарантує, що тільки одна транзакція одночасно визначає наступний order
4. Унікальне обмеження `UNIQUE(travel_plan_id, order)` в БД забезпечує додатковий захист

**Приклад:**

```bash
# У плані вже є: Paris(order:1) → Rome(order:2)
# User A: POST /api/travel-plans/1/locations {"name": "Madrid"}
#   → Транзакція блокує рядки, знаходить max(order)=2, призначає order=3
# User B одночасно: POST /api/travel-plans/1/locations {"name": "Barcelona"}
#   → Транзакція чекає, потім знаходить max(order)=3, призначає order=4
# Результат: обидві локації мають унікальні порядкові номери
```

---

### Проблема 3: Concurrent Location Updates

**Як вирішено:** Parent-level versioning - використання версії батьківського `TravelPlan` замість додавання версії до кожної локації.

**Код рішення:**

```python
# app/crud.py
def update_location(
    db: Session,
    location_id: int,
    location_update: schemas.LocationUpdate,
    expected_version: Optional[int] = None
):
    db_location = get_location(db, location_id)
    if not db_location:
        raise NotFoundError(f"Location with id {location_id} not found")

    # Перевірка версії батьківського плану (parent-level versioning)
    if expected_version is not None:
        db_plan = get_travel_plan(db, db_location.travel_plan_id)
        if db_plan.version != expected_version:
            raise ConflictError(
                f"Version conflict: travel plan version mismatch. "
                f"Expected {expected_version}, but current is {db_plan.version}"
            )

    # Оновлення полів локації
    update_data = location_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_location, field, value)

    # Оновлюємо версію батьківського плану
    db_plan = get_travel_plan(db, db_location.travel_plan_id)
    db_plan.version += 1

    db.commit()
    db.refresh(db_location)
    return db_location
```

**Як працює:**

1. Користувач читає локацію та отримує версію батьківського плану
2. При оновленні локації передається версія плану через query параметр `?version=X`
3. Сервер перевіряє, чи версія плану не змінилась
4. Якщо версія співпадає → оновлення виконується, версія плану збільшується
5. Якщо версія не співпадає → 409 Conflict

**Приклад конфлікту:**

```bash
# User A: GET /api/travel-plans/1 → version=1, locations[0].budget=50
# User B: GET /api/travel-plans/1 → version=1, locations[0].notes="Book tickets"
# User A: PUT /api/locations/1?version=1 {"budget": 75} → успіх, план version=2
# User B: PUT /api/locations/1?version=1 {"notes": "Booked!"} → 409 Conflict
# User B: GET /api/travel-plans/1 → version=2, locations[0].budget=75
# User B: PUT /api/locations/1?version=2 {"notes": "Booked!"} → успіх, план version=3
```

**Чому parent-level versioning?**

- Менше складності (не потрібно версіонувати кожну локацію)
- Консистентність даних на рівні всього плану
- Захист від втрати оновлень при одночасному редагуванні різних локацій

---

## Додаткові заходи безпеки

1. **Унікальне обмеження в БД**: `UNIQUE(travel_plan_id, order)` гарантує унікальність порядку локацій
2. **Транзакції**: Всі операції виконуються в транзакціях для забезпечення ACID
3. **SELECT FOR UPDATE**: Блокування рядків під час визначення порядку локацій
4. **Валідація**: Pydantic схеми перевіряють вхідні дані перед обробкою
5. **Обробка помилок**: Правильні HTTP статус коди (409 для конфліктів, 404 для не знайдених ресурсів)
6. **Захист від SQL Injection**: SQLAlchemy використовує параметризовані запити

---

## Висновки

Проект успішно реалізує всі вимоги лабораторної роботи:

- ✅ CRUD операції для планів подорожей та локацій
- ✅ Optimistic locking для запобігання втрати даних при конкурентних оновленнях
- ✅ Автоматичне впорядкування локацій з захистом від конфліктів
- ✅ Parent-level versioning для локацій
- ✅ Правильні HTTP статус коди
- ✅ Валідація вхідних даних
- ✅ Захист від SQL injection через SQLAlchemy
- ✅ Повна документація API (Swagger)
- ✅ Тестові сценарії (Hurl)

Всі три проблеми конкурентного доступу вирішені з використанням оптимальних підходів для монолітної системи з реляційною БД.

