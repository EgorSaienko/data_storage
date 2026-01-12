# Ключовий код API

## 1. Optimistic Locking (crud.py)

```python
def update_travel_plan(db, plan_id, plan_update):
    db_plan = get_travel_plan(db, plan_id)

    # Перевірка версії
    if db_plan.version != plan_update.version:
        raise ConflictError(f"Version conflict: expected {plan_update.version}, got {db_plan.version}")

    # Оновлення та інкремент версії
    db_plan.version += 1
    db.commit()
```

## 2. Pessimistic Locking (crud.py)

```python
def get_max_order(db, plan_id):
    # SELECT FOR UPDATE блокує рядки до commit
    result = db.execute(
        select(func.max(models.Location.order))
        .where(models.Location.travel_plan_id == plan_id)
        .with_for_update()
    )
    return result.scalar() or 0
```

## 3. Parent-Level Versioning (crud.py)

```python
def update_location(db, location_id, location_update, expected_version=None):
    db_location = get_location(db, location_id)

    # Перевіряємо версію батьківського плану
    if expected_version:
        db_plan = get_travel_plan(db, db_location.travel_plan_id)
        if db_plan.version != expected_version:
            raise ConflictError("Version conflict")

    # Оновлюємо версію плану при зміні локації
    db_plan.version += 1
    db.commit()
```

## 4. Модель з версією (models.py)

```python
class TravelPlan(Base):
    __tablename__ = "travel_plans"
    id = Column(Integer, primary_key=True)
    title = Column(String(255), nullable=False)
    version = Column(Integer, nullable=False, default=1)  # Optimistic Locking
    locations = relationship("Location", cascade="all, delete-orphan")
```
