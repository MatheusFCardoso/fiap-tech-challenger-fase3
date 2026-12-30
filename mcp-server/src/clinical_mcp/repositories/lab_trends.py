from clinical_mcp.repositories.clinical import fetch_page


async def series_page(db, args):
    conditions = [
        "patient_id = %s", "category = 'laboratory'", "value_type = 'numeric'",
        "value_numeric IS NOT NULL", "value_numeric NOT IN ('NaN', 'Infinity', '-Infinity')",
    ]
    values = [args.patient_id]
    for clause, value in (
        ("code = %s", args.code), ("code_system = %s", args.code_system),
        ("observed_at >= %s", args.date_from), ("observed_at < (%s::date + 1)", args.date_to),
    ):
        if value is not None:
            conditions.append(clause)
            values.append(value)

    # Rank before pagination. A tie for second place may involve a third record.
    groups = """
        (WITH ranked AS (
            SELECT o.*,
                row_number() OVER (series ORDER BY observed_at DESC, id) AS position,
                count(*) OVER series AS sample_count,
                CASE WHEN bool_or(is_synthetic IS FALSE) OVER series THEN false
                     WHEN bool_and(is_synthetic IS TRUE) OVER series THEN true END AS series_synthetic,
                count(*) OVER (PARTITION BY code, code_system, unit, description, observed_at) AS at_timestamp,
                count(*) OVER (PARTITION BY code, code_system) AS assay_count
            FROM clinical.observations o WHERE FILTERS
            WINDOW series AS (PARTITION BY code, code_system, unit, description)
        )
        SELECT code, code_system, unit, description, sample_count, assay_count,
            bool_or(at_timestamp > 1) AS ambiguous_date,
            series_synthetic AS is_synthetic,
            jsonb_agg(jsonb_build_object(
                'id', id, 'observed_at', observed_at, 'unit', unit,
                'value_numeric', value_numeric::text, 'source_system', source_system,
                'source_record_key', source_record_key, 'is_synthetic', is_synthetic
            ) ORDER BY observed_at, id) AS observations
        FROM ranked WHERE position <= 2
        GROUP BY code, code_system, unit, description, sample_count, assay_count, series_synthetic
        ) groups
    """
    groups = groups.replace("FILTERS", " AND ".join(conditions))
    return await fetch_page(
        db, "clinical.observations", "*", groups, ["TRUE"], values,
        "code, code_system NULLS LAST, unit NULLS LAST, description", args, "is_synthetic",
    )
