"""Exercise the real PostgreSQL query with synthetic rows supplied by a read-only SELECT."""
import unittest
from uuid import UUID

from psycopg.types.json import Jsonb

from clinical_mcp.database.connection import snapshot
from clinical_mcp.schemas.arguments import LabTrends
from clinical_mcp.services.lab_trends import lab_trends


PATIENT = UUID(int=1)
OTHER = UUID(int=2)


def observation(day, value, **overrides):
    return {
        "id": str(UUID(int=day)), "patient_id": str(PATIENT), "code": "4548-4",
        "code_system": "LOINC", "description": "Hemoglobina glicada (HbA1c)",
        "category": "laboratory", "value_type": "numeric", "value_numeric": value,
        "unit": "%", "observed_at": f"2026-01-{day:02}T10:00:00Z",
        "source_system": "fixture", "source_record_key": f"record-{day}", "is_synthetic": True,
        **overrides,
    }


class FixtureConnection:
    def __init__(self, db, rows):
        self.db = db
        self.rows = Jsonb(rows)

    async def execute(self, statement, params):
        source = "jsonb_populate_recordset(NULL::clinical.observations, %s)"
        return await self.db.execute(statement.replace("FROM clinical.observations o", f"FROM {source} o"),
                                     [self.rows, *params])


class TrendsTest(unittest.IsolatedAsyncioTestCase):
    async def page(self, *rows, **filters):
        async with snapshot() as db:
            return await lab_trends(FixtureConnection(db, rows), LabTrends(patient_id=PATIENT, **filters))

    async def test_directions_precision_zero_and_references(self):
        for earlier, latest, direction, absolute, signed, percent in (
            ("4", "6", "increasing", "2", "2", "50.00"),
            ("6", "3", "decreasing", "3", "-3", "-50.00"),
            ("4", "4", "stable", "0", "0", "0.00"),
            ("0", "5", "increasing", "5", "5", None),
            ("10000000000000000.1", "10000000000000000.2", "increasing", "0.1",
             "0.1", "0.00"),
        ):
            with self.subTest(latest=latest, earlier=earlier):
                page = await self.page(observation(3, latest), observation(1, "99"), observation(2, earlier))
                item, = page["items"]
                self.assertEqual(
                    (item["trend"], item["absolute_difference"], item["signed_change"],
                     item["relative_change_pct"]),
                    (direction, absolute, signed, percent),
                )
                self.assertEqual([r["source_record_key"] for r in item["observations"]], ["record-2", "record-3"])

    async def test_validity_patient_and_period(self):
        rows = [observation(1, "5"), observation(2, None), observation(3, "NaN"),
                observation(4, "Infinity"), observation(5, "3", value_type="text"),
                observation(6, "10", category="vital-signs"), observation(7, "12", patient_id=str(OTHER)),
                observation(8, "15"), observation(9, "22", code_system="OTHER")]
        page = await self.page(*rows, date_from="2026-01-01", date_to="2026-01-07", code_system="LOINC")
        item, = page["items"]
        self.assertEqual(item["trend"], "insufficient_data")
        self.assertEqual(item["sample_count"], 1)
        self.assertIsNone(item["absolute_difference"])
        self.assertIsNone(item["signed_change"])
        self.assertIsNone(item["relative_change_pct"])
        self.assertEqual((await self.page(*rows, code="missing"))["items"], [])
        self.assertEqual((await self.page(observation(1, None)))["total"], 0)

    async def test_incompatible_groups_and_pagination(self):
        for changes in ({"unit": "mmol/mol"}, {"description": "Outro protocolo de coleta"}):
            rows = [observation(1, "7"), observation(2, "8", **changes)]
            page = await self.page(*rows)
            self.assertEqual(page["total"], 2)
            for item in page["items"]:
                self.assertEqual(item["trend"], "not_comparable")
                self.assertIsNone(item["absolute_difference"])
                self.assertIsNone(item["signed_change"])
                self.assertIsNone(item["relative_change_pct"])
            tail = await self.page(*rows, limit=1, offset=1)
            self.assertEqual(tail["items"], page["items"][1:])

    async def test_ambiguous_second_place_and_unknown_conditions(self):
        same_day = "2026-01-01T10:00:00Z"
        for rows, reason in (
            ([observation(1, "5"), observation(2, "6", observed_at=same_day), observation(3, "8")],
             "ambiguous_timestamp"),
            ([observation(d, "6", description="Glicose (sem informação de jejum)") for d in (1, 2)],
             "unverified_collection_conditions"),
            ([observation(d, "6", unit=None) for d in (1, 2)], "missing_unit_or_system"),
        ):
            item, = (await self.page(*rows))["items"]
            self.assertEqual((item["trend"], item["reason"]), ("not_comparable", reason))
            self.assertIsNone(item["absolute_difference"])
            self.assertIsNone(item["signed_change"])
            self.assertIsNone(item["relative_change_pct"])

    async def test_requested_rounding_and_zero_serialization(self):
        cases = (
            ("8.5", "7.1", "-1.4", "-16.47"),
            ("7.1", "8.5", "1.4", "19.72"),
            ("7.0", "7.0", "0", "0.00"),
            ("0", "5", "5", None),
            ("1", "1.005", "0.005", "0.50"),
            ("100", "100.005", "0.005", "0.01"),
            ("100", "99.995", "-0.005", "-0.01"),
            ("-0", "0", "0", None),
        )
        for previous, current, signed, percentage in cases:
            with self.subTest(previous=previous, current=current):
                item, = (await self.page(
                    observation(1, previous), observation(2, current),
                ))["items"]
                self.assertEqual(item["signed_change"], signed)
                self.assertEqual(item["absolute_difference"], signed.lstrip("-"))
                self.assertEqual(item["relative_change_pct"], percentage)


if __name__ == "__main__":
    unittest.main()
