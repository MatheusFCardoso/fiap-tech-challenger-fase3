from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Limit = Annotated[int, Field(ge=1, le=100, strict=True)]
Status = Literal["PENDING", "SCHEDULED", "IN_PROGRESS", "COMPLETED", "CANCELLED"]


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Page(Arguments):
    limit: Limit = 20
    offset: Annotated[int, Field(ge=0, le=9223372036854775807, strict=True)] = 0


class Search(Page):
    query: Text


class Patient(Arguments):
    patient_id: UUID


class PatientPage(Page, Patient):
    pass


class DatedPage(PatientPage):
    date_from: date | None = None
    date_to: date | None = None

    @model_validator(mode="after")
    def validate_interval(self):
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from deve ser anterior ou igual a date_to")
        return self


class Conditions(PatientPage):
    clinical_status: Text | None = None
    code: Text | None = None


class Medications(PatientPage):
    status: Text | None = None


class Allergies(PatientPage):
    category: Text | None = None
    clinical_status: Text | None = None


class Encounters(DatedPage):
    encounter_type: Text | None = None


class Procedures(DatedPage):
    encounter_id: UUID | None = None


class Notes(Procedures):
    limit: Limit = 10
    note_type: Text | None = None


class Labs(DatedPage):
    code: Text | None = None
    exam_order_id: UUID | None = None


class History(DatedPage):
    limit: Limit = 50
    code: Text
    code_system: Text | None = None


class Orders(DatedPage):
    statuses: Annotated[list[Status], Field(max_length=5)] | None = None


class LabTrends(DatedPage):
    code: Text | None = None
    code_system: Text | None = None
