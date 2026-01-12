from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List
from app import crud, schemas
from app.database import get_db

router = APIRouter(prefix="/api/travel-plans", tags=["travel-plans"])


@router.get("", response_model=List[schemas.TravelPlanListResponse])
def list_travel_plans(
    skip: int = Query(0, ge=0, description="Кількість записів для пропуску"),
    limit: int = Query(100, ge=1, le=1000, description="Максимальна кількість записів"),
    db: Session = Depends(get_db)
):
    """Отримати список планів подорожей з пагінацією"""
    plans = crud.get_travel_plans(db, skip=skip, limit=limit)
    return plans


@router.post("", response_model=schemas.TravelPlanResponse, status_code=201)
def create_travel_plan(
    plan: schemas.TravelPlanCreate,
    db: Session = Depends(get_db)
):
    """Створити новий план подорожі"""
    try:
        return crud.create_travel_plan(db, plan)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{plan_id}", response_model=schemas.TravelPlanResponse)
def get_travel_plan(
    plan_id: int,
    db: Session = Depends(get_db)
):
    """Отримати план подорожі з локаціями"""
    plan = crud.get_travel_plan(db, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail=f"Travel plan with id {plan_id} not found")
    return plan


@router.put("/{plan_id}", response_model=schemas.TravelPlanResponse)
def update_travel_plan(
    plan_id: int,
    plan_update: schemas.TravelPlanUpdate,
    db: Session = Depends(get_db)
):
    """
    Оновити план подорожі з перевіркою версії (optimistic locking).
    
    Якщо версія не співпадає - повертається 409 Conflict.
    """
    try:
        return crud.update_travel_plan(db, plan_id, plan_update)
    except crud.NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except crud.ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{plan_id}", status_code=204)
def delete_travel_plan(
    plan_id: int,
    db: Session = Depends(get_db)
):
    """Видалити план подорожі (каскадне видалення локацій)"""
    try:
        crud.delete_travel_plan(db, plan_id)
        return None
    except crud.NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


