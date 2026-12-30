"""Opt-in test through the live Compose HTTP transport and synthetic seed."""
import unittest

from lab.context import SECTIONS, retrieve
from lab.mcp_client import execute


class SyntheticRecordTest(unittest.TestCase):
    def test_seed(self):
        names = {tool["name"] for tool in execute()}
        self.assertEqual(names, set(SECTIONS.values()) | {"search_patients", "get_patient_summary", "get_observation_history"})
        result = execute("search_patients", {"query": "DEMO-DM2-001"})
        self.assertEqual(result["total"], 1)
        patient = result["items"][0]["id"]
        context = retrieve(execute, patient, SECTIONS, 2)
        self.assertEqual(len(context), len(SECTIONS))
        trends = context["get_patient_lab_trends"]["records"]
        a1c = next(row for row in trends if row["code"] == "4548-4")
        self.assertEqual(a1c["trend"], "decreasing")
        self.assertEqual(a1c["absolute_difference"], "0.6")
        self.assertEqual([obs["value_numeric"] for obs in a1c["observations"]], ["7.1", "6.5"])
        summary = execute("get_patient_summary", {"patient_id": patient})
        self.assertEqual(summary["patient"]["id"], patient)
        observations = execute("get_observation_history", {"patient_id": patient, "code": "4548-4"})
        self.assertGreater(observations["total"], 0)


if __name__ == "__main__":
    unittest.main()
