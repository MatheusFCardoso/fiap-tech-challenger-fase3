from dataclasses import dataclass

from clinical_mcp.repositories import clinical as repo
from clinical_mcp.services.lab_trends import lab_trends
from clinical_mcp.schemas import arguments as schema


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    arguments: type[schema.Arguments]
    collection: repo.Collection | None = None


async def summary(db, record):
    patient_id = record["id"]
    sections = (
        ("conditions", repo.CONDITIONS, schema.Conditions),
        ("recent_labs", repo.LABS, schema.Labs),
        ("medications", repo.MEDICATIONS, schema.Medications),
        ("allergies", repo.ALLERGIES, schema.Allergies),
        ("open_exam_orders", repo.ORDERS, schema.Orders),
        ("last_encounter", repo.ENCOUNTERS, schema.Encounters),
    )
    result = {"patient": record}
    missing = {}
    for name, collection, model in sections:
        filters = {"statuses": ["PENDING", "SCHEDULED", "IN_PROGRESS"]} if collection == repo.ORDERS else {}
        args = model(patient_id=patient_id, limit=1 if collection == repo.ENCOUNTERS else 10, **filters)
        page = await repo.records(db, args, collection)
        missing[name] = page["total"] == 0
        result[name] = next(iter(page["items"]), None) if collection == repo.ENCOUNTERS else page
    result["sections_without_records"] = missing
    result["missing_patient_fields"] = [key for key, value in record.items() if value is None]
    return result


async def query(db, tool, args, settings):
    if isinstance(args, schema.Search):
        return await repo.search(db, args, settings)
    record = await repo.patient(db, args.patient_id, settings)
    if isinstance(args, schema.LabTrends):
        return await lab_trends(db, args)
    if tool.collection:
        return await repo.records(db, args, tool.collection)
    if tool.name == "get_patient_summary":
        return await summary(db, record)
    return record
