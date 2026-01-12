"""
CRUD операції з підтримкою шардування
"""

from sqlalchemy.orm import Session
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from typing import List, Optional, Dict, Any
from uuid import UUID
import uuid

from app import models_sharding as models, schemas_sharding as schemas
from app.sharding import ShardingManager, get_sharding_manager


class ConflictError(Exception):
    pass


class NotFoundError(Exception):
    pass


class ShardingError(Exception):
    pass


# ============================================================================
# TRAVEL PLANS (з шардуванням)
# ============================================================================

def get_travel_plan(plan_id: str) -> Optional[Dict[str, Any]]:
    """
    Отримує план подорожі з відповідного шарду.
    
    Args:
        plan_id: UUID плану
        
    Returns:
        Dict з даними плану та інформацією про шард
    """
    manager = get_sharding_manager()
    shard_key = manager.get_shard_key(plan_id)
    
    with manager.session_scope(plan_id) as session:
        plan = session.query(models.TravelPlan).filter(
            models.TravelPlan.id == UUID(plan_id)
        ).first()
        
        if plan:
            # Завантажуємо локації
            locations = session.query(models.Location).filter(
                models.Location.travel_plan_id == UUID(plan_id)
            ).order_by(models.Location.order).all()
            
            return {
                'plan': plan,
                'locations': locations,
                'shard': shard_key
            }
    return None


def get_travel_plans(skip: int = 0, limit: int = 100) -> List[Dict[str, Any]]:
    """
    Отримує плани з УСІХ шардів.
    
    Увага: Це дорога операція, яка запитує всі 16 БД!
    Для production краще використовувати пагінацію по шардах.
    
    Args:
        skip: Кількість записів для пропуску
        limit: Максимальна кількість записів
        
    Returns:
        Список планів з усіх шардів
    """
    manager = get_sharding_manager()
    all_plans = []
    
    with manager.all_sessions_scope() as sessions:
        for shard_key, session in sessions.items():
            plans = session.query(models.TravelPlan).all()
            for plan in plans:
                all_plans.append({
                    'plan': plan,
                    'shard': shard_key
                })
    
    # Сортуємо за датою створення та застосовуємо пагінацію
    all_plans.sort(key=lambda x: x['plan'].created_at, reverse=True)
    return all_plans[skip:skip + limit]


def create_travel_plan(plan_data: schemas.TravelPlanCreate, target_shard: Optional[str] = None) -> Dict[str, Any]:
    """
    Створює план подорожі у відповідному шарді.
    
    Args:
        plan_data: Дані для створення плану
        target_shard: Опціональний шард (hex 0-f). Якщо не вказано - випадковий.
        
    Returns:
        Dict з даними створеного плану та інформацією про шард
    """
    manager = get_sharding_manager()
    
    # Генеруємо UUID з урахуванням бажаного шарду
    plan_id = manager.generate_id_for_shard(target_shard)
    shard_key = manager.get_shard_key(plan_id)
    
    with manager.session_scope(plan_id) as session:
        db_plan = models.TravelPlan(
            id=UUID(plan_id),
            title=plan_data.title,
            description=plan_data.description,
            budget=plan_data.budget,
            version=1
        )
        session.add(db_plan)
        session.flush()
        session.refresh(db_plan)
        
        return {
            'plan': db_plan,
            'shard': shard_key
        }


def update_travel_plan(plan_id: str, plan_update: schemas.TravelPlanUpdate) -> Dict[str, Any]:
    """
    Оновлює план подорожі з Optimistic Locking.
    
    Args:
        plan_id: UUID плану
        plan_update: Дані для оновлення
        
    Returns:
        Dict з даними оновленого плану
        
    Raises:
        NotFoundError: Якщо план не знайдено
        ConflictError: Якщо версія не співпадає
    """
    manager = get_sharding_manager()
    shard_key = manager.get_shard_key(plan_id)
    
    with manager.session_scope(plan_id) as session:
        db_plan = session.query(models.TravelPlan).filter(
            models.TravelPlan.id == UUID(plan_id)
        ).first()
        
        if not db_plan:
            raise NotFoundError(f"Travel plan {plan_id} not found")
        
        # Перевірка версії (Optimistic Locking)
        if db_plan.version != plan_update.version:
            raise ConflictError(
                f"Version conflict: expected {plan_update.version}, got {db_plan.version}"
            )
        
        # Оновлюємо поля
        update_data = plan_update.model_dump(exclude_unset=True, exclude={'version'})
        for field, value in update_data.items():
            setattr(db_plan, field, value)
        
        db_plan.version += 1
        session.flush()
        session.refresh(db_plan)
        
        return {
            'plan': db_plan,
            'shard': shard_key
        }


def delete_travel_plan(plan_id: str) -> bool:
    """
    Видаляє план подорожі (каскадно з локаціями).
    
    Args:
        plan_id: UUID плану
        
    Returns:
        True якщо видалено успішно
        
    Raises:
        NotFoundError: Якщо план не знайдено
    """
    manager = get_sharding_manager()
    
    with manager.session_scope(plan_id) as session:
        db_plan = session.query(models.TravelPlan).filter(
            models.TravelPlan.id == UUID(plan_id)
        ).first()
        
        if not db_plan:
            raise NotFoundError(f"Travel plan {plan_id} not found")
        
        session.delete(db_plan)
    
    return True


# ============================================================================
# LOCATIONS (шард визначається за plan_id)
# ============================================================================

def get_location(plan_id: str, location_id: str) -> Optional[Dict[str, Any]]:
    """
    Отримує локацію з шарду плану.
    
    Args:
        plan_id: UUID плану (визначає шард)
        location_id: UUID локації
        
    Returns:
        Dict з даними локації
    """
    manager = get_sharding_manager()
    shard_key = manager.get_shard_key(plan_id)
    
    with manager.session_scope(plan_id) as session:
        location = session.query(models.Location).filter(
            models.Location.id == UUID(location_id),
            models.Location.travel_plan_id == UUID(plan_id)
        ).first()
        
        if location:
            return {
                'location': location,
                'shard': shard_key
            }
    return None


def get_max_order(session: Session, plan_id: str) -> int:
    """
    Отримує максимальний order для локацій плану.
    Використовує SELECT FOR UPDATE для уникнення race condition.
    """
    result = session.execute(
        select(func.coalesce(func.max(models.Location.order), 0))
        .where(models.Location.travel_plan_id == UUID(plan_id))
        .with_for_update()
    )
    return result.scalar() or 0


def create_location(plan_id: str, location_data: schemas.LocationCreate) -> Dict[str, Any]:
    """
    Створює локацію в тому ж шарді, що і план.
    
    Args:
        plan_id: UUID плану (визначає шард)
        location_data: Дані для створення локації
        
    Returns:
        Dict з даними створеної локації
        
    Raises:
        NotFoundError: Якщо план не знайдено
    """
    manager = get_sharding_manager()
    shard_key = manager.get_shard_key(plan_id)
    
    # Генеруємо UUID для локації з тим же шардом, що і план
    location_id = manager.generate_id_for_shard(shard_key)
    
    with manager.session_scope(plan_id) as session:
        # Перевіряємо існування плану
        db_plan = session.query(models.TravelPlan).filter(
            models.TravelPlan.id == UUID(plan_id)
        ).first()
        
        if not db_plan:
            raise NotFoundError(f"Travel plan {plan_id} not found")
        
        # Визначаємо order
        order = location_data.order if location_data.order else get_max_order(session, plan_id) + 1
        
        db_location = models.Location(
            id=UUID(location_id),
            travel_plan_id=UUID(plan_id),
            name=location_data.name,
            description=location_data.description,
            budget=location_data.budget,
            notes=location_data.notes,
            order=order
        )
        
        try:
            session.add(db_location)
            session.flush()
            session.refresh(db_location)
        except IntegrityError:
            session.rollback()
            # Повторна спроба з новим order
            db_location.order = get_max_order(session, plan_id) + 1
            session.add(db_location)
            session.flush()
            session.refresh(db_location)
        
        return {
            'location': db_location,
            'shard': shard_key
        }


def update_location(plan_id: str, location_id: str, 
                   location_update: schemas.LocationUpdate,
                   expected_version: Optional[int] = None) -> Dict[str, Any]:
    """
    Оновлює локацію з Parent-Level Versioning.
    
    Args:
        plan_id: UUID плану (визначає шард)
        location_id: UUID локації
        location_update: Дані для оновлення
        expected_version: Очікувана версія плану (опціонально)
        
    Returns:
        Dict з даними оновленої локації
        
    Raises:
        NotFoundError: Якщо локацію не знайдено
        ConflictError: Якщо версія плану не співпадає
    """
    manager = get_sharding_manager()
    shard_key = manager.get_shard_key(plan_id)
    
    with manager.session_scope(plan_id) as session:
        db_location = session.query(models.Location).filter(
            models.Location.id == UUID(location_id),
            models.Location.travel_plan_id == UUID(plan_id)
        ).first()
        
        if not db_location:
            raise NotFoundError(f"Location {location_id} not found")
        
        # Parent-Level Versioning
        if expected_version is not None:
            db_plan = session.query(models.TravelPlan).filter(
                models.TravelPlan.id == UUID(plan_id)
            ).first()
            if db_plan.version != expected_version:
                raise ConflictError(
                    f"Version conflict: expected {expected_version}, got {db_plan.version}"
                )
        
        # Оновлюємо поля
        update_data = location_update.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_location, field, value)
        
        # Оновлюємо версію батьківського плану
        db_plan = session.query(models.TravelPlan).filter(
            models.TravelPlan.id == UUID(plan_id)
        ).first()
        db_plan.version += 1
        
        session.flush()
        session.refresh(db_location)
        
        return {
            'location': db_location,
            'shard': shard_key
        }


def delete_location(plan_id: str, location_id: str) -> bool:
    """
    Видаляє локацію.
    
    Args:
        plan_id: UUID плану (визначає шард)
        location_id: UUID локації
        
    Returns:
        True якщо видалено успішно
        
    Raises:
        NotFoundError: Якщо локацію не знайдено
    """
    manager = get_sharding_manager()
    
    with manager.session_scope(plan_id) as session:
        db_location = session.query(models.Location).filter(
            models.Location.id == UUID(location_id),
            models.Location.travel_plan_id == UUID(plan_id)
        ).first()
        
        if not db_location:
            raise NotFoundError(f"Location {location_id} not found")
        
        # Оновлюємо версію батьківського плану
        db_plan = session.query(models.TravelPlan).filter(
            models.TravelPlan.id == UUID(plan_id)
        ).first()
        if db_plan:
            db_plan.version += 1
        
        session.delete(db_location)
    
    return True
