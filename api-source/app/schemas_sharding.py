"""
Pydantic Schemas для шардування з UUID ключами
"""

from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List
from decimal import Decimal
from datetime import datetime
from uuid import UUID


class LocationBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    budget: Optional[Decimal] = None
    notes: Optional[str] = None
    order: Optional[int] = None


class LocationCreate(LocationBase):
    pass


class LocationUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    budget: Optional[Decimal] = None
    notes: Optional[str] = None
    order: Optional[int] = None


class LocationResponse(LocationBase):
    id: UUID
    travel_plan_id: UUID
    order: int
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TravelPlanBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    budget: Optional[Decimal] = None


class TravelPlanCreate(TravelPlanBase):
    pass


class TravelPlanUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    budget: Optional[Decimal] = None
    version: int = Field(..., description="Версія для optimistic locking")


class TravelPlanResponse(TravelPlanBase):
    id: UUID
    version: int
    created_at: datetime
    updated_at: datetime
    locations: List[LocationResponse] = []
    shard: Optional[str] = Field(None, description="Шард, де зберігаються дані")
    model_config = ConfigDict(from_attributes=True)


class TravelPlanListResponse(BaseModel):
    id: UUID
    title: str
    description: Optional[str] = None
    budget: Optional[Decimal] = None
    version: int
    created_at: datetime
    updated_at: datetime
    shard: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class ShardInfoResponse(BaseModel):
    """Інформація про шарди"""
    total_shards: int
    shards: dict
    version: int
