from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class TicketCreate(BaseModel):
    title: str = Field(min_length=5, max_length=160)
    description: str = Field(min_length=10, max_length=5000)
    requester: str = Field(min_length=2, max_length=120)


class TicketStatusUpdate(BaseModel):
    status: Literal["Open", "In Progress", "Resolved"]


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: str
    requester: str
    category: str
    priority: str
    status: str
    ai_summary: str | None
    ai_category: str | None
    ai_priority: str | None
    ai_steps: list[str] | None
    ai_provider: str | None
    created_at: datetime


class AIAnalysis(BaseModel):
    summary: str
    category: str
    priority: Literal["Low", "Medium", "High", "Critical"]
    suggested_steps: list[str]
    provider: str
