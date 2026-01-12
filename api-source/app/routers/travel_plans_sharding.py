"""
API роутер для Travel Plans з підтримкою шардування
"""

from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional
from uuid import UUID

from app import crud_sharding as crud, schemas_sharding as schemas
from app.sharding import get_sharding_manager, ShardingManager

router = APIRouter(prefix="/api/travel-plans", tags=["travel-plans"])


@router.get("", response_model=List[schemas.TravelPlanListResponse])
def list_travel_plans(skip: int = 0, limit: int = 100):
    """
    Отримує список планів з УСІХ шардів.
    
    Увага: Це дорога операція! Для production рекомендується
    використовувати пагінацію по окремих шардах.
    """
    results = crud.get_travel_plans(skip=skip, limit=limit)
    return [
        schemas.TravelPlanListResponse(
            id=r['plan'].id,
            title=r['plan'].title,
            description=r['plan'].description,
            budget=r['plan'].budget,
            version=r['plan'].version,
            created_at=r['plan'].created_at,
            updated_at=r['plan'].updated_at,
            shard=r['shard']
        )
        for r in results
    ]


@router.post("", response_model=schemas.TravelPlanResponse, status_code=201)
def create_travel_plan(
    plan: schemas.TravelPlanCreate,
    target_shard: Optional[str] = Query(None, regex="^[0-9a-f]$", description="Target shard (hex 0-f)")
):
    """
    Створює новий план подорожі.
    
    Можна вказати target_shard (hex 0-f) для розміщення в конкретному шарді.
    Якщо не вказано - шард визначається автоматично.
    """
    result = crud.create_travel_plan(plan, target_shard=target_shard)
    return schemas.TravelPlanResponse(
        id=result['plan'].id,
        title=result['plan'].title,
        description=result['plan'].description,
        budget=result['plan'].budget,
        version=result['plan'].version,
        created_at=result['plan'].created_at,
        updated_at=result['plan'].updated_at,
        locations=[],
        shard=result['shard']
    )


@router.get("/shards", response_model=schemas.ShardInfoResponse)
def get_shards_info():
    """Повертає інформацію про всі шарди"""
    manager = get_sharding_manager()
    return schemas.ShardInfoResponse(
        total_shards=16,
        shards={k: manager.get_shard_info(k) for k in manager.get_all_shard_keys()},
        version=manager._mapping_version
    )


@router.get("/{plan_id}", response_model=schemas.TravelPlanResponse)
def get_travel_plan(plan_id: UUID):
    """Отримує план подорожі за UUID"""
    result = crud.get_travel_plan(str(plan_id))
    if not result:
        raise HTTPException(status_code=404, detail="Not found")
    
    return schemas.TravelPlanResponse(
        id=result['plan'].id,
        title=result['plan'].title,
        description=result['plan'].description,
        budget=result['plan'].budget,
        version=result['plan'].version,
        created_at=result['plan'].created_at,
        updated_at=result['plan'].updated_at,
        locations=[
            schemas.LocationResponse(
                id=loc.id,
                travel_plan_id=loc.travel_plan_id,
                name=loc.name,
                description=loc.description,
                budget=loc.budget,
                notes=loc.notes,
                order=loc.order,
                created_at=loc.created_at,
                updated_at=loc.updated_at
            )
            for loc in result['locations']
        ],
        shard=result['shard']
    )


@router.put("/{plan_id}", response_model=schemas.TravelPlanResponse)
def update_travel_plan(plan_id: UUID, plan_update: schemas.TravelPlanUpdate):
    """Оновлює план подорожі з Optimistic Locking"""
    try:
        result = crud.update_travel_plan(str(plan_id), plan_update)
        return schemas.TravelPlanResponse(
            id=result['plan'].id,
            title=result['plan'].title,
            description=result['plan'].description,
            budget=result['plan'].budget,
            version=result['plan'].version,
            created_at=result['plan'].created_at,
            updated_at=result['plan'].updated_at,
            locations=[],
            shard=result['shard']
        )
    except crud.NotFoundError:
        raise HTTPException(status_code=404, detail="Not found")
    except crud.ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.delete("/{plan_id}", status_code=204)
def delete_travel_plan(plan_id: UUID):
    """Видаляє план подорожі"""
    try:
        crud.delete_travel_plan(str(plan_id))
    except crud.NotFoundError:
        raise HTTPException(status_code=404, detail="Not found")
