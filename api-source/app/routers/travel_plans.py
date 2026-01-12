from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List
from app import crud, schemas
from app.database import get_db

router = APIRouter(prefix="/api/travel-plans", tags=["travel-plans"])


@router.get("", response_model=List[schemas.TravelPlanListResponse])
def list_travel_plans(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_travel_plans(db, skip=skip, limit=limit)


@router.post("", response_model=schemas.TravelPlanResponse, status_code=201)
def create_travel_plan(plan: schemas.TravelPlanCreate, db: Session = Depends(get_db)):
    return crud.create_travel_plan(db, plan)


@router.get("/{plan_id}", response_model=schemas.TravelPlanResponse)
def get_travel_plan(plan_id: int, db: Session = Depends(get_db)):
    plan = crud.get_travel_plan(db, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Not found")
    return plan


@router.put("/{plan_id}", response_model=schemas.TravelPlanResponse)
def update_travel_plan(plan_id: int, plan_update: schemas.TravelPlanUpdate, db: Session = Depends(get_db)):
    try:
        return crud.update_travel_plan(db, plan_id, plan_update)
    except crud.NotFoundError:
        raise HTTPException(status_code=404, detail="Not found")
    except crud.ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.delete("/{plan_id}", status_code=204)
def delete_travel_plan(plan_id: int, db: Session = Depends(get_db)):
    try:
        crud.delete_travel_plan(db, plan_id)
    except crud.NotFoundError:
        raise HTTPException(status_code=404, detail="Not found")
