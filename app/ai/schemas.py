"""Pydantic schemas for structured generation."""
from __future__ import annotations
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class ToolCall(BaseModel):
    tool: str
    arguments: Dict[str, Any] = Field(default_factory=dict)

class RouterDecision(BaseModel):
    intent: str
    tool: Optional[str] = None
    arguments: Dict[str, Any] = Field(default_factory=dict)
    needs_confirmation: bool = False
    response: Optional[str] = None

class ResearchPlanStep(BaseModel):
    step: int
    action: str
    tool: Optional[str] = None
    query: Optional[str] = None

class ResearchPlan(BaseModel):
    goal: str
    steps: List[ResearchPlanStep]
