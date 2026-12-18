"""Pydantic schemas for KSHAN Geniffy persistent memory endpoints."""
from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class GeniffyMemorySaveRequest(BaseModel):
    shop_id: uuid.UUID
    scope_type: str = Field(..., pattern="^(SHOP|CUSTOMER|SUPPLIER|WORKFLOW)$")
    scope_id: str = Field(..., min_length=1, max_length=120)
    title: str = Field(..., min_length=2, max_length=240)
    text: str = Field(..., min_length=3, max_length=15000)
    external_id: Optional[str] = Field(default=None, max_length=160)
    labels: Dict[str, str] = Field(default_factory=dict)
    consent_granted: bool = False


class GeniffyMemorySaveResponse(BaseModel):
    ref_id: uuid.UUID
    space_name: str
    source_id: str
    external_id: str
    geniffy_status: str
    degraded: bool = False


class GeniffyMemoryRetrieveRequest(BaseModel):
    shop_id: uuid.UUID
    scope_type: str = Field(..., pattern="^(SHOP|CUSTOMER|SUPPLIER|WORKFLOW)$")
    scope_id: str = Field(..., min_length=1, max_length=120)
    query: str = Field(..., min_length=1, max_length=1000)
    question: Optional[str] = Field(default=None, max_length=1000)
    labels: Optional[Dict[str, str]] = None
    limit: int = Field(default=10, ge=1, le=25)


class GeniffyWorkflowContinueRequest(BaseModel):
    shop_id: uuid.UUID
    workflow_id: str = Field(..., min_length=1, max_length=120)
    query: str = Field(..., min_length=1, max_length=1000)
    continuation_action: str = Field(default="resume_operational_context", max_length=120)
    notes: Optional[str] = None


class GeniffyMemoryCorrectRequest(BaseModel):
    shop_id: uuid.UUID
    scope_type: str = Field(..., pattern="^(SHOP|CUSTOMER|SUPPLIER|WORKFLOW)$")
    scope_id: str = Field(..., min_length=1, max_length=120)
    memory_id: int
    corrected_text: str = Field(..., min_length=3, max_length=2000)
