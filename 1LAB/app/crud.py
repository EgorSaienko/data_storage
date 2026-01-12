from sqlalchemy.orm import Session
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from typing import List, Optional
from app import models, schemas
from decimal import Decimal


class ConflictError(Exception):
    """Виняток для конфліктів версій при optimistic locking"""
    pass


class NotFoundError(Exception):
    """Виняток для відсутніх ресурсів"""
    pass


def get_travel_plan(db: Session, plan_id: int) -> Optional[models.TravelPlan]:
    """Отримати план подорожі за ID"""
    return db.query(models.TravelPlan).filter(models.TravelPlan.id == plan_id).first()


def get_travel_plans(db: Session, skip: int = 0, limit: int = 100) -> List[models.TravelPlan]:
    """Отримати список планів подорожей з пагінацією"""
    return db.query(models.TravelPlan).offset(skip).limit(limit).all()


def create_travel_plan(db: Session, plan: schemas.TravelPlanCreate) -> models.TravelPlan:
    """Створити новий план подорожі"""
    db_plan = models.TravelPlan(
        title=plan.title,
        description=plan.description,
        budget=plan.budget,
        version=1
    )
    db.add(db_plan)
    db.commit()
    db.refresh(db_plan)
    return db_plan


def update_travel_plan(
    db: Session, 
    plan_id: int, 
    plan_update: schemas.TravelPlanUpdate
) -> models.TravelPlan:
    """
    Оновити план подорожі з перевіркою версії (optimistic locking).
    
    Проблема 1: Concurrent Plan Updates
    Використовуємо version для перевірки, чи не змінився план під час редагування.
    Якщо версія не співпадає - виникає конфлікт.
    """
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


def delete_travel_plan(db: Session, plan_id: int) -> bool:
    """Видалити план подорожі (каскадне видалення локацій)"""
    db_plan = get_travel_plan(db, plan_id)
    if not db_plan:
        raise NotFoundError(f"Travel plan with id {plan_id} not found")
    
    db.delete(db_plan)
    db.commit()
    return True


def get_location(db: Session, location_id: int) -> Optional[models.Location]:
    """Отримати локацію за ID"""
    return db.query(models.Location).filter(models.Location.id == location_id).first()


def get_locations_by_plan(db: Session, plan_id: int) -> List[models.Location]:
    """Отримати всі локації плану подорожі"""
    return db.query(models.Location).filter(
        models.Location.travel_plan_id == plan_id
    ).order_by(models.Location.order).all()


def get_max_order(db: Session, plan_id: int) -> int:
    """
    Отримати максимальний порядок локацій для плану.
    Використовується SELECT FOR UPDATE для блокування під час конкурентного доступу.
    """
    result = db.execute(
        select(func.coalesce(func.max(models.Location.order), 0))
        .where(models.Location.travel_plan_id == plan_id)
        .with_for_update()
    )
    max_order = result.scalar() or 0
    return max_order


def create_location(
    db: Session, 
    plan_id: int, 
    location: schemas.LocationCreate
) -> models.Location:
    """
    Створити нову локацію з автоматичним впорядкуванням.
    
    Проблема 2: Sequential Location Addition
    Використовуємо SELECT FOR UPDATE для блокування рядків під час визначення
    наступного порядкового номера. Це гарантує унікальність порядку навіть
    при одночасному додаванні локацій різними користувачами.
    """
    # Перевірка існування плану
    db_plan = get_travel_plan(db, plan_id)
    if not db_plan:
        raise NotFoundError(f"Travel plan with id {plan_id} not found")
    
    # Визначення порядку локації
    if location.order is None:
        # Автоматичне впорядкування: беремо максимальний order + 1
        # SELECT FOR UPDATE блокує рядки до завершення транзакції
        max_order = get_max_order(db, plan_id)
        order = max_order + 1
    else:
        order = location.order
    
    db_location = models.Location(
        travel_plan_id=plan_id,
        name=location.name,
        description=location.description,
        budget=location.budget,
        notes=location.notes,
        order=order
    )
    
    try:
        db.add(db_location)
        db.commit()
        db.refresh(db_location)
        return db_location
    except IntegrityError as e:
        db.rollback()
        # Якщо порушено унікальність order - повторюємо з новим значенням
        if "unique constraint" in str(e).lower() or "duplicate key" in str(e).lower():
            max_order = get_max_order(db, plan_id)
            db_location.order = max_order + 1
            db.add(db_location)
            db.commit()
            db.refresh(db_location)
            return db_location
        raise


def update_location(
    db: Session,
    location_id: int,
    location_update: schemas.LocationUpdate,
    expected_version: Optional[int] = None
) -> models.Location:
    """
    Оновити локацію.
    
    Проблема 3: Concurrent Location Updates
    Використовуємо parent-level versioning: перевіряємо версію батьківського
    TravelPlan замість додавання версії до кожної локації. Це забезпечує
    консистентність даних та уникнення втрати оновлень.
    """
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
    
    # Оновлення полів
    update_data = location_update.model_dump(exclude_unset=True)
    
    # Якщо змінюється order, перевіряємо унікальність
    if 'order' in update_data and update_data['order'] != db_location.order:
        new_order = update_data['order']
        # Перевірка, чи не зайнятий цей order іншою локацією
        existing = db.query(models.Location).filter(
            models.Location.travel_plan_id == db_location.travel_plan_id,
            models.Location.order == new_order,
            models.Location.id != location_id
        ).first()
        if existing:
            raise ValueError(f"Order {new_order} is already taken by another location")
    
    for field, value in update_data.items():
        setattr(db_location, field, value)
    
    # Оновлюємо версію батьківського плану
    db_plan = get_travel_plan(db, db_location.travel_plan_id)
    db_plan.version += 1
    
    try:
        db.commit()
        db.refresh(db_location)
        return db_location
    except IntegrityError as e:
        db.rollback()
        if "unique constraint" in str(e).lower():
            raise ValueError(f"Order conflict: another location already has this order")
        raise


def delete_location(db: Session, location_id: int) -> bool:
    """Видалити локацію"""
    db_location = get_location(db, location_id)
    if not db_location:
        raise NotFoundError(f"Location with id {location_id} not found")
    
    plan_id = db_location.travel_plan_id
    
    db.delete(db_location)
    
    # Оновлюємо версію батьківського плану
    db_plan = get_travel_plan(db, plan_id)
    if db_plan:
        db_plan.version += 1
    
    db.commit()
    return True


