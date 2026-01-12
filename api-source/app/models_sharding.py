"""
SQLAlchemy Models для шардування з UUID ключами
"""

from sqlalchemy import Column, String, Text, Numeric, ForeignKey, TIMESTAMP, Integer, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.ext.declarative import declarative_base
import uuid

Base = declarative_base()


class TravelPlan(Base):
    """Модель плану подорожі з UUID ключем для шардування"""
    __tablename__ = "travel_plans"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(255), nullable=False)
    description = Column(Text)
    budget = Column(Numeric(10, 2))
    version = Column(Integer, nullable=False, default=1)  # Optimistic Locking
    created_at = Column(TIMESTAMP, server_default=func.now(), nullable=False)
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now(), nullable=False)

    locations = relationship("Location", back_populates="travel_plan", cascade="all, delete-orphan")


class Location(Base):
    """Модель локації з UUID ключем"""
    __tablename__ = "locations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    travel_plan_id = Column(UUID(as_uuid=True), ForeignKey("travel_plans.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    budget = Column(Numeric(10, 2))
    notes = Column(Text)
    order = Column(Integer, nullable=False)
    created_at = Column(TIMESTAMP, server_default=func.now(), nullable=False)
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now(), nullable=False)

    travel_plan = relationship("TravelPlan", back_populates="locations")

    __table_args__ = (
        UniqueConstraint('travel_plan_id', 'order', name='uq_location_plan_order'),
    )
