"""Pydantic schemas for delivery orders, agents, location tracking, assignment, and route optimization."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.modules.logistics.models import DeliveryStatus


class DeliveryAgentRegister(BaseModel):
    shop_id: uuid.UUID
    user_phone: Optional[str] = None
    vehicle_type: str = Field(default="TWO_WHEELER", max_length=40)
    capacity_kg: float = Field(default=25.0, gt=0)
    max_concurrent_orders: int = Field(default=4, ge=1, le=20)
    current_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    current_lng: Optional[float] = Field(default=None, ge=-180, le=180)


class DeliveryAgentRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    shop_id: uuid.UUID
    vehicle_type: str
    capacity_kg: float
    is_available: bool
    active_load: int
    max_concurrent_orders: int
    current_lat: Optional[float]
    current_lng: Optional[float]

    model_config = {"from_attributes": True}


class DeliveryCreateRequest(BaseModel):
    transaction_id: uuid.UUID
    delivery_address: str = Field(..., min_length=3, max_length=1000)
    destination_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    destination_lng: Optional[float] = Field(default=None, ge=-180, le=180)
    deadline_at: Optional[datetime] = None
    weight_kg: float = Field(default=2.0, gt=0)


class DeliveryAssignRequest(BaseModel):
    agent_id: Optional[uuid.UUID] = None  # Omit for automatic assignment engine


class DeliveryLocationUpdate(BaseModel):
    device_id: str = Field(..., min_length=1, max_length=128)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    accuracy_meters: float = Field(default=15.0, ge=0)


class DeliveryCompleteRequest(BaseModel):
    otp_code: str = Field(..., min_length=4, max_length=10)


class DeliveryExceptionRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class DeliveryOrderRead(BaseModel):
    id: uuid.UUID
    shop_id: uuid.UUID
    transaction_id: uuid.UUID
    customer_user_id: Optional[uuid.UUID]
    assigned_agent_id: Optional[uuid.UUID]
    status: DeliveryStatus
    delivery_address: str
    destination_lat: Optional[float]
    destination_lng: Optional[float]
    estimated_arrival_at: Optional[datetime]
    picking_list_json: List[Dict[str, Any]]
    packing_verified: bool
    attempts_count: int
    failure_reason: Optional[str]
    otp_verified_at: Optional[datetime]
    proof_storage_key: Optional[str]
    completed_at: Optional[datetime]
    dev_otp_preview: Optional[str] = None

    model_config = {"from_attributes": True}


class RouteOptimizeRequest(BaseModel):
    shop_id: uuid.UUID
    delivery_ids: List[uuid.UUID] = Field(..., min_length=1)


class DeliveryOrderListResponse(BaseModel):
    items: List[DeliveryOrderRead]
    total: int
    limit: int
    offset: int
