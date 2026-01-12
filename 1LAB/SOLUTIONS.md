# Рішення проблем конкурентного доступу

## Проблема 1: Concurrent Plan Updates

**Опис проблеми:**
Коли два користувачі одночасно читають план, а потім намагаються його оновити, один з оновлень може бути втрачено.

**Рішення: Optimistic Locking через поле `version`**

### Реалізація:

```python
# app/crud.py - функція update_travel_plan

def update_travel_plan(db: Session, plan_id: int, plan_update: schemas.TravelPlanUpdate):
    db_plan = get_travel_plan(db, plan_id)

    # Перевірка версії для optimistic locking
    if db_plan.version != plan_update.version:
        raise ConflictError("Version conflict")

    # Оновлення полів
    update_data = plan_update.model_dump(exclude_unset=True, exclude={'version'})
    for field, value in update_data.items():
        setattr(db_plan, field, value)

    # Збільшуємо версію
    db_plan.version += 1

    db.commit()
    return db_plan
```

### Як це працює:

1. Користувач читає план і отримує поточну версію (наприклад, version=1)
2. Користувач вносить зміни і відправляє запит з version=1
3. Сервер перевіряє, чи версія не змінилась
4. Якщо версія співпадає - оновлення виконується, version збільшується
5. Якщо версія не співпадає - повертається 409 Conflict

### Приклад використання:

```bash
# User A читає план
GET /api/travel-plans/1
# Response: {"id": 1, "version": 1, "budget": 2000}

# User B читає план
GET /api/travel-plans/1
# Response: {"id": 1, "version": 1, "budget": 2000}

# User A оновлює budget
PUT /api/travel-plans/1
{"budget": 2500, "version": 1}
# Response: {"id": 1, "version": 2, "budget": 2500}

# User B намагається оновити зі старою версією
PUT /api/travel-plans/1
{"title": "New Title", "version": 1}
# Response: 409 Conflict - "Version conflict: expected version 1, but current version is 2"
```

---

## Проблема 2: Sequential Location Addition

**Опис проблеми:**
Коли два користувачі одночасно додають локації до плану, обидві можуть отримати однаковий порядковий номер (order).

**Рішення: SELECT FOR UPDATE + автоматичне впорядкування**

### Реалізація:

```python
# app/crud.py - функції get_max_order та create_location

def get_max_order(db: Session, plan_id: int) -> int:
    """Отримати максимальний порядок з блокуванням рядків"""
    result = db.execute(
        select(func.coalesce(func.max(models.Location.order), 0))
        .where(models.Location.travel_plan_id == plan_id)
        .with_for_update()  # Блокуємо рядки до завершення транзакції
    )
    return result.scalar() or 0

def create_location(db: Session, plan_id: int, location: schemas.LocationCreate):
    # Якщо order не вказано - автоматично призначаємо наступний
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

### Як це працює:

1. `SELECT FOR UPDATE` блокує відповідні рядки до завершення транзакції
2. Інші транзакції, які намагаються прочитати ці рядки, чекають
3. Це гарантує, що тільки одна транзакція одночасно визначає наступний order
4. Унікальне обмеження `UNIQUE(travel_plan_id, order)` в БД забезпечує додатковий захист

### Приклад використання:

```bash
# User A додає локацію (order не вказано)
POST /api/travel-plans/1/locations
{"name": "Madrid"}
# Транзакція блокує рядки, знаходить max(order)=2, призначає order=3

# User B одночасно додає локацію
POST /api/travel-plans/1/locations
{"name": "Barcelona"}
# Транзакція чекає, поки User A завершить, потім знаходить max(order)=3, призначає order=4

# Результат: обидві локації мають унікальні порядкові номери
```

---

## Проблема 3: Concurrent Location Updates

**Опис проблеми:**
Коли два користувачі одночасно оновлюють одну локацію, одне з оновлень може бути втрачено.

**Рішення: Parent-level Versioning**

Замість додавання версії до кожної локації, використовуємо версію батьківського `TravelPlan`. Це забезпечує:

- Консистентність даних на рівні всього плану
- Менше складності (не потрібно версіонувати кожну локацію)
- Захист від втрати оновлень

### Реалізація:

```python
# app/crud.py - функція update_location

def update_location(
    db: Session,
    location_id: int,
    location_update: schemas.LocationUpdate,
    expected_version: Optional[int] = None
):
    db_location = get_location(db, location_id)

    # Перевірка версії батьківського плану
    if expected_version is not None:
        db_plan = get_travel_plan(db, db_location.travel_plan_id)
        if db_plan.version != expected_version:
            raise ConflictError("Version conflict: travel plan version mismatch")

    # Оновлення полів локації
    update_data = location_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_location, field, value)

    # Оновлюємо версію батьківського плану
    db_plan = get_travel_plan(db, db_location.travel_plan_id)
    db_plan.version += 1

    db.commit()
    return db_location
```

### Як це працює:

1. Користувач читає локацію та отримує версію батьківського плану
2. При оновленні локації передається версія плану через query параметр `?version=X`
3. Сервер перевіряє, чи версія плану не змінилась
4. Якщо версія співпадає - оновлення виконується, версія плану збільшується
5. Якщо версія не співпадає - повертається 409 Conflict

### Приклад використання:

```bash
# User A читає локацію та план
GET /api/travel-plans/1
# Response: {"id": 1, "version": 1, "locations": [{"id": 1, "budget": 50}]}

# User B читає ту саму локацію та план
GET /api/travel-plans/1
# Response: {"id": 1, "version": 1, "locations": [{"id": 1, "notes": "Book tickets"}]}

# User A оновлює budget
PUT /api/locations/1?version=1
{"budget": 75}
# Response: {"id": 1, "budget": 75}, план version стає 2

# User B намагається оновити notes зі старою версією
PUT /api/locations/1?version=1
{"notes": "Tickets booked!"}
# Response: 409 Conflict - "Version conflict: travel plan version mismatch"

# User B отримує актуальну версію та повторює оновлення
GET /api/travel-plans/1
# Response: {"id": 1, "version": 2, "locations": [{"id": 1, "budget": 75}]}

PUT /api/locations/1?version=2
{"notes": "Tickets booked!"}
# Response: {"id": 1, "notes": "Tickets booked!"}, план version стає 3
```

---

## Чому version, а не updated_at?

Хоча `updated_at` показує час останнього оновлення, він не підходить для optimistic locking:

1. **Проблема з точністю**: Два оновлення можуть відбутись в один і той самий момент (мілісекунди)
2. **Проблема з часовими поясами**: Різні сервери можуть мати різний час
3. **Проблема з атомарністю**: Порівняння timestamp не гарантує унікальність

`version` - це атомарний лічильник, який гарантовано збільшується на 1 при кожному оновленні, що робить його ідеальним для optimistic locking.

---

## Додаткові заходи безпеки

1. **Унікальне обмеження в БД**: `UNIQUE(travel_plan_id, order)` гарантує унікальність порядку локацій
2. **Транзакції**: Всі операції виконуються в транзакціях для забезпечення ACID
3. **SELECT FOR UPDATE**: Блокування рядків під час визначення порядку локацій
4. **Валідація**: Pydantic схеми перевіряють вхідні дані перед обробкою
5. **Обробка помилок**: Правильні HTTP статус коди (409 для конфліктів, 404 для не знайдених ресурсів)

