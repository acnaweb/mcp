"""Contratos externos versionados: HTTP e eventos de negócio."""
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4
from pydantic import BaseModel, ConfigDict, Field


class NewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    principal: str = Field(min_length=3, max_length=120, pattern=r"^[A-Za-z0-9._+@-]+$")
    dataset_id: str = Field(min_length=3, max_length=80, pattern=r"^[a-z0-9_]+$")
    justification: str = Field(min_length=8, max_length=500)


class Decision(str, Enum):
    approve = "approve"
    reject = "reject"


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Decision
    approver: str = Field(min_length=3, max_length=120)


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: str
    schema_version: int = 1
    correlation_id: str
    occurred_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    attempt: int = 0
    data: dict[str, str]


def event_for(event_type: str, request_id: str) -> Event:
    return Event(event_type=event_type, correlation_id=request_id, data={"request_id": request_id})
