from sqlalchemy.orm import Session
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from typing import List, Optional
from app import models, schemas


class ConflictError(Exception):
    pass


class NotFoundError(Exception):
    pass


# TRAVEL PLANS

def get_travel_plan(db: Session, plan_id: int) -> Optional[models.TravelPlan]:
    return db.query(models.TravelPlan).filter(models.TravelPlan.id == plan_id).first()


def get_travel_plans(db: Session, skip: int = 0, limit: int = 100) -> List[models.TravelPlan]:
    return db.query(models.TravelPlan).offset(skip).limit(limit).all()


def create_travel_plan(db: Session, plan: schemas.TravelPlanCreate) -> models.TravelPlan:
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


def update_travel_plan(db: Session, plan_id: int, plan_update: schemas.TravelPlanUpdate) -> models.TravelPlan:
    """Optimistic Locking: перевіряємо version перед оновленням"""
    db_plan = get_travel_plan(db, plan_id)
    if not db_plan:
        raise NotFoundError(f"Travel plan {plan_id} not found")
    
    # Перевірка версії
    if db_plan.version != plan_update.version:
        raise ConflictError(f"Version conflict: expected {plan_update.version}, got {db_plan.version}")
    
    update_data = plan_update.model_dump(exclude_unset=True, exclude={'version'})
    for field, value in update_data.items():
        setattr(db_plan, field, value)
    
    db_plan.version += 1
    db.commit()
    db.refresh(db_plan)
    return db_plan


def delete_travel_plan(db: Session, plan_id: int) -> bool:
    db_plan = get_travel_plan(db, plan_id)
    if not db_plan:
        raise NotFoundError(f"Travel plan {plan_id} not found")
    db.delete(db_plan)
    db.commit()
    return True


# LOCATIONS

def get_location(db: Session, location_id: int) -> Optional[models.Location]:
    return db.query(models.Location).filter(models.Location.id == location_id).first()


def get_max_order(db: Session, plan_id: int) -> int:
    """Pessimistic Locking: SELECT FOR UPDATE блокує рядки"""
    result = db.execute(
        select(func.coalesce(func.max(models.Location.order), 0))
        .where(models.Location.travel_plan_id == plan_id)
        .with_for_update()
    )
    return result.scalar() or 0


def create_location(db: Session, plan_id: int, location: schemas.LocationCreate) -> models.Location:
    """SELECT FOR UPDATE для уникнення race condition при визначенні order"""
    db_plan = get_travel_plan(db, plan_id)
    if not db_plan:
        raise NotFoundError(f"Travel plan {plan_id} not found")
    
    order = location.order if location.order else get_max_order(db, plan_id) + 1
    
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
    except IntegrityError:
        db.rollback()
        db_location.order = get_max_order(db, plan_id) + 1
        db.add(db_location)
        db.commit()
        db.refresh(db_location)
        return db_location


def update_location(db: Session, location_id: int, location_update: schemas.LocationUpdate, 
                   expected_version: Optional[int] = None) -> models.Location:
    """Parent-Level Versioning: перевіряємо версію батьківського плану"""
    db_location = get_location(db, location_id)
    if not db_location:
        raise NotFoundError(f"Location {location_id} not found")
    
    if expected_version is not None:
        db_plan = get_travel_plan(db, db_location.travel_plan_id)
        if db_plan.version != expected_version:
            raise ConflictError(f"Version conflict: expected {expected_version}, got {db_plan.version}")
    
    update_data = location_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_location, field, value)
    
    # Оновлюємо версію батьківського плану
    db_plan = get_travel_plan(db, db_location.travel_plan_id)
    db_plan.version += 1
    
    db.commit()
    db.refresh(db_location)
    return db_location


def delete_location(db: Session, location_id: int) -> bool:
    db_location = get_location(db, location_id)
    if not db_location:
        raise NotFoundError(f"Location {location_id} not found")
    
    db_plan = get_travel_plan(db, db_location.travel_plan_id)
    db.delete(db_location)
    if db_plan:
        db_plan.version += 1
    db.commit()
    return True
