import os
from dataclasses import dataclass
from datetime import date
from uuid import UUID


@dataclass(frozen=True)
class Settings:
    synthetic_only: bool
    patient_ids: tuple[UUID, ...]
    reference_date: date | None


def load_settings() -> Settings:
    scope = os.environ.get("MCP_PATIENT_SCOPE", "synthetic")
    reference = os.environ.get("MCP_REFERENCE_DATE")
    return Settings(
        synthetic_only=scope == "synthetic",
        patient_ids=() if scope == "synthetic" else tuple(UUID(s.strip()) for s in scope.split(",") if s.strip()),
        reference_date=date.fromisoformat(reference) if reference else None,
    )
