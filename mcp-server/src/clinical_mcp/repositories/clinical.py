from dataclasses import dataclass

from clinical_mcp.schemas.arguments import DatedPage
from clinical_mcp.services.errors import ClinicalError


@dataclass(frozen=True)
class Collection:
    table: str
    timestamp: str
    filters: tuple[str, ...] = ()
    practitioner: bool = False
    laboratory: bool = False
    chronological: bool = False


# All SQL identifiers below come exclusively from these server-owned definitions.
CONDITIONS = Collection("conditions", "started_on", ("clinical_status", "code"))
MEDICATIONS = Collection("medications", "started_at", ("status",))
ALLERGIES = Collection("allergies", "started_on", ("category", "clinical_status"))
ENCOUNTERS = Collection("encounters", "started_at", ("encounter_type",), practitioner=True)
PROCEDURES = Collection("procedures", "performed_at", ("encounter_id",), practitioner=True)
NOTES = Collection("clinical_notes", "recorded_at", ("encounter_id", "note_type"), practitioner=True)
LABS = Collection("observations", "observed_at", ("code", "exam_order_id"), laboratory=True)
HISTORY = Collection("observations", "observed_at", ("code", "code_system"), chronological=True)
ORDERS = Collection("exam_orders", "requested_at", practitioner=True)


def page(total, args, rows, source, synthetic):
    return {
        "total": total, "count": len(rows), "limit": args.limit, "offset": args.offset,
        "has_more": args.offset + len(rows) < total, "items": rows,
        "metadata": {"source": source, "is_synthetic": synthetic},
    }


async def fetch_page(db, source, fields, tables, predicates, values, order, args, synthetic_column):
    clause = " FROM " + tables + " WHERE " + " AND ".join(predicates)
    # Unknown provenance stays null unless a known non-synthetic row is present.
    aggregate = (
        "SELECT count(*) AS total, CASE "
        f"WHEN bool_or({synthetic_column} IS FALSE) THEN false "
        f"WHEN count(*) > 0 AND bool_and({synthetic_column} IS TRUE) THEN true "
        "END AS is_synthetic"
    )
    count = await db.execute(aggregate + clause, values)
    metadata = await count.fetchone()
    cursor = await db.execute(
        "SELECT " + fields + clause + " ORDER BY " + order + " LIMIT %s OFFSET %s",
        [*values, args.limit, args.offset],
    )
    return page(metadata["total"], args, await cursor.fetchall(), source, metadata["is_synthetic"])


async def search(db, args, settings):
    predicates = ["(strpos(lower(full_name), lower(%s)) > 0 OR strpos(lower(medical_record_number), lower(%s)) > 0)"]
    values = [args.query, args.query]
    if settings.synthetic_only:
        predicates.append("is_synthetic IS TRUE")
    else:
        predicates.append("id = ANY(%s::uuid[])")
        values.append(list(settings.patient_ids))
    return await fetch_page(
        db, "clinical.patients",
        "id, full_name, medical_record_number, birth_date, source_record_key, source_system, is_synthetic",
        "clinical.patients", predicates, values, "full_name, id", args,
        "is_synthetic",
    )


async def patient(db, patient_id, settings):
    if not settings.synthetic_only and patient_id not in settings.patient_ids:
        raise ClinicalError("ACCESS_DENIED")
    cursor = await db.execute(
        """SELECT p.*, COALESCE(%s::date, CURRENT_DATE) AS reference_date,
            extract(year FROM age(COALESCE(%s::date, CURRENT_DATE)::timestamp, birth_date))::int AS age
            FROM clinical.patients p WHERE p.id = %s""",
        (settings.reference_date, settings.reference_date, patient_id),
    )
    record = await cursor.fetchone()
    if record is None:
        raise ClinicalError("PATIENT_NOT_FOUND")
    if settings.synthetic_only and record["is_synthetic"] is not True:
        raise ClinicalError("ACCESS_DENIED")
    return record


async def records(db, args, collection):
    table = "clinical." + collection.table
    tables = table + " r"
    fields = "r.*"
    if collection.practitioner:
        tables += " LEFT JOIN clinical.practitioners p ON p.id = r.practitioner_id"
        fields += ", p.full_name AS practitioner_name, p.specialty AS practitioner_specialty"
    predicates = ["r.patient_id = %s"]
    values = [args.patient_id]
    for field in collection.filters:
        value = getattr(args, field)
        if value is not None:
            predicates.append(f"r.{field} = %s")
            values.append(value)
    if collection.laboratory:
        predicates.append("r.category = 'laboratory'")
    if collection == ORDERS and args.statuses is not None:
        predicates.append("r.status = ANY(%s::text[])")
        values.append(args.statuses)
    timestamp = "r." + collection.timestamp
    if isinstance(args, DatedPage):
        if args.date_from:
            predicates.append(timestamp + " >= %s")
            values.append(args.date_from)
        if args.date_to:
            predicates.append(timestamp + " < (%s::date + 1)")
            values.append(args.date_to)
    direction = " ASC" if collection.chronological else " DESC"
    result = await fetch_page(
        db, table, fields, tables, predicates, values, timestamp + direction + ", r.id",
        args, "r.is_synthetic",
    )
    return {"patient_id": args.patient_id, **result}
