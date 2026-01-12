"""
API роутер для Locations з підтримкою шардування
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from uuid import UUID

from app import crud_sharding as crud, schemas_sharding as schemas

router = APIRouter(prefix="/api", tags=["locations"])


@router.post("/travel-plans/{plan_id}/locations", response_model=schemas.LocationResponse, status_code=201)
def create_location(plan_id: UUID, location: schemas.LocationCreate):
    """
    Створює локацію для плану.
    
    Локація автоматично зберігається в тому ж шарді, що і план.
    """
    try:
        result = crud.create_location(str(plan_id), location)
        return schemas.LocationResponse(
            id=result['location'].id,
            travel_plan_id=result['location'].travel_plan_id,
            name=result['location'].name,
            description=result['location'].description,
            budget=result['location'].budget,
            notes=result['location'].notes,
            order=result['location'].order,
            created_at=result['location'].created_at,
            updated_at=result['location'].updated_at
        )
    except crud.NotFoundError:
        raise HTTPException(status_code=404, detail="Plan not found")


@router.get("/travel-plans/{plan_id}/locations/{location_id}", response_model=schemas.LocationResponse)
def get_location(plan_id: UUID, location_id: UUID):
    """Отримує локацію за UUID"""
    result = crud.get_location(str(plan_id), str(location_id))
    if not result:
        raise HTTPException(status_code=404, detail="Not found")
    
    return schemas.LocationResponse(
        id=result['location'].id,
        travel_plan_id=result['location'].travel_plan_id,
        name=result['location'].name,
        description=result['location'].description,
        budget=result['location'].budget,
        notes=result['location'].notes,
        order=result['location'].order,
        created_at=result['location'].created_at,
        updated_at=result['location'].updated_at
    )


@router.put("/travel-plans/{plan_id}/locations/{location_id}", response_model=schemas.LocationResponse)
def update_location(
    plan_id: UUID,
    location_id: UUID,
    location_update: schemas.LocationUpdate,
    version: Optional[int] = Query(None, description="Expected plan version for optimistic locking")
):
    """Оновлює локацію з Parent-Level Versioning"""
    try:
        result = crud.update_location(
            str(plan_id), 
            str(location_id), 
            location_update, 
            expected_version=version
        )
        return schemas.LocationResponse(
            id=result['location'].id,
            travel_plan_id=result['location'].travel_plan_id,
            name=result['location'].name,
            description=result['location'].description,
            budget=result['location'].budget,
            notes=result['location'].notes,
            order=result['location'].order,
            created_at=result['location'].created_at,
            updated_at=result['location'].updated_at
        )
    except crud.NotFoundError:
        raise HTTPException(status_code=404, detail="Not found")
    except crud.ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.delete("/travel-plans/{plan_id}/locations/{location_id}", status_code=204)
def delete_location(plan_id: UUID, location_id: UUID):
    """Видаляє локацію"""
    try:
        crud.delete_location(str(plan_id), str(location_id))
    except crud.NotFoundError:
        raise HTTPException(status_code=404, detail="Not found")
