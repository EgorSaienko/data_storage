from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from app import crud, schemas
from app.database import get_db

router = APIRouter(prefix="/api", tags=["locations"])


@router.post("/travel-plans/{plan_id}/locations", response_model=schemas.LocationResponse, status_code=201)
def create_location(
    plan_id: int,
    location: schemas.LocationCreate,
    db: Session = Depends(get_db)
):
    """
    Додати локацію до плану подорожі.
    
    Якщо order не вказано - автоматично призначається наступний порядковий номер.
    """
    try:
        return crud.create_location(db, plan_id, location)
    except crud.NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/locations/{location_id}", response_model=schemas.LocationResponse)
def update_location(
    location_id: int,
    location_update: schemas.LocationUpdate,
    version: Optional[int] = Query(None, description="Версія батьківського плану для optimistic locking"),
    db: Session = Depends(get_db)
):
    """
    Оновити локацію.
    
    Для забезпечення консистентності можна передати версію батьківського плану
    через query параметр ?version=X. Якщо версія не співпадає - повертається 409 Conflict.
    """
    try:
        return crud.update_location(db, location_id, location_update, expected_version=version)
    except crud.NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except crud.ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/locations/{location_id}", status_code=204)
def delete_location(
    location_id: int,
    db: Session = Depends(get_db)
):
    """Видалити локацію"""
    try:
        crud.delete_location(db, location_id)
        return None
    except crud.NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

