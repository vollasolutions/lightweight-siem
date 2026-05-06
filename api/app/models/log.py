from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class LogCreate(BaseModel):
    timestamp: datetime | None = None
    source: str = Field(..., min_length=1, max_length=255)
    level: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARN|WARNING|ERROR|CRITICAL|FATAL)$")
    message: str = Field(..., min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class LogResponse(BaseModel):
    id: int
    timestamp: datetime
    received_at: datetime
    source: str
    level: str
    message: str
    metadata: dict[str, Any]

    class Config:
        from_attributes = True


class LogBatchCreate(BaseModel):
    logs: list[LogCreate] = Field(..., min_length=1, max_length=1000)


class LogQuery(BaseModel):
    q: str | None = None
    source: str | None = None
    level: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    limit: int = Field(default=100, ge=1, le=1000)
    offset: int = Field(default=0, ge=0)


class LogStats(BaseModel):
    total_logs: int
    by_level: dict[str, int]
    by_source: dict[str, int]
    time_range: dict[str, datetime | None]
