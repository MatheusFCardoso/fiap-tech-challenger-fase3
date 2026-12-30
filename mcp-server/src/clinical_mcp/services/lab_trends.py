from decimal import Decimal, ROUND_HALF_UP, localcontext

from clinical_mcp.repositories.lab_trends import series_page
from clinical_mcp.schemas.responses import LabTrendItem


def comparable_description(code, system, description):
    # The seed identifies this assay by both its LOINC code and its exact label.
    if (system, code, description) == ("LOINC", "4548-4", "Hemoglobina glicada (HbA1c)"):
        return True
    # Accept only explicit collection qualifiers. Never infer fasting from an order.
    return description.casefold().endswith((" (em jejum)", " (pós-prandial)", " (sem jejum)"))


def decimal_string(value: Decimal) -> str:
    """Serialize a Decimal without scientific notation or a negative zero."""
    if value == 0:
        value = Decimal(0)
    return format(value, "f")


def percentage_string(value: Decimal) -> str:
    """Serialize a percentage with the public contract's two decimal places."""
    with localcontext() as ctx:
        ctx.prec = max(34, value.adjusted() + 3, len(value.as_tuple().digits) + 3)
        rounded = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if rounded == 0:
        rounded = rounded.copy_abs()
    return format(rounded, "f")


def calculate(series):
    item = series.copy()
    assay_count = item.pop("assay_count")
    tied = item.pop("ambiguous_date")
    count = item["sample_count"]
    item.update(
        trend="not_comparable",
        reason=None,
        absolute_difference=None,
        signed_change=None,
        relative_change_pct=None,
    )
    if count < 2:
        if count == assay_count:
            item.update(trend="insufficient_data", reason="single_result")
        else:
            item["reason"] = "incompatible_series"
    elif tied:
        item["reason"] = "ambiguous_timestamp"
    elif not item["unit"] or not item["unit"].strip() or not item["code_system"]:
        item["reason"] = "missing_unit_or_system"
    elif not comparable_description(item["code"], item["code_system"], item["description"]):
        item["reason"] = "unverified_collection_conditions"
    else:
        previous, current = (Decimal(row["value_numeric"]) for row in item["observations"])
        with localcontext() as ctx:
            # Exact subtraction even for operands with very different scales.
            ctx.prec = max(34, max(previous.adjusted(), current.adjusted())
                           - min(previous.as_tuple().exponent, current.as_tuple().exponent) + 3)
            delta = current - previous
            if delta == 0:
                delta = Decimal(0)
            item["absolute_difference"] = decimal_string(abs(delta))
            item["signed_change"] = decimal_string(delta)
            item["trend"] = "increasing" if delta > 0 else "decreasing" if delta < 0 else "stable"
            if previous:
                ctx.prec = 34
                item["relative_change_pct"] = percentage_string((delta * 100) / abs(previous))
            else:
                item["reason"] = "zero_baseline"
    return item


async def lab_trends(db, args):
    page = await series_page(db, args)
    items = [LabTrendItem.model_validate(calculate(row)).model_dump(mode="json") for row in page["items"]]
    return {"patient_id": args.patient_id, **page, "items": items}
