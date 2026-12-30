from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class LabTrendObservation(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: UUID
    observed_at: datetime
    value_numeric: str
    unit: str | None = None
    source_system: str | None = None
    source_record_key: str | None = None
    is_synthetic: bool | None = None


class LabTrendItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    code: str
    code_system: str | None = None
    unit: str | None = None
    description: str
    sample_count: int
    is_synthetic: bool | None = None
    observations: list[LabTrendObservation]
    trend: Literal["increasing", "decreasing", "stable", "insufficient_data", "not_comparable"]
    reason: str | None = None
    absolute_difference: str | None = None
    signed_change: str | None = None
    relative_change_pct: str | None = None
