"""Run from the Compose project root against the bundled synthetic seed."""
import json
import subprocess
import unittest


class ProtocolTest(unittest.TestCase):
    def connect(self, *environment):
        command = ["docker", "compose", "exec", "-T", *environment, "mcp-server",
                   "python", "-m", "clinical_mcp.server"]
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

        def close():
            process.stdin.close()
            try:
                process.wait(timeout=10)
            finally:
                process.kill()
                process.stdout.close()

        self.addCleanup(close)

        def send(message):
            process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
            process.stdin.flush()

        def request(method, params):
            send({"method": method, "params": params, "id": 1})
            response = json.loads(process.stdout.readline())
            return response["result"]

        request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                               "clientInfo": {"name": "smoke-test", "version": "1"}})
        send({"method": "notifications/initialized"})
        return request

    def test_seeded_tools(self):
        request = self.connect()
        names = {tool["name"] for tool in request("tools/list", {})["tools"]}
        self.assertEqual(len(names), 13)

        def call(tool, **arguments):
            response = request("tools/call", {"name": tool, "arguments": arguments})
            self.assertFalse(response.get("isError"), response.get("structuredContent", {}).get("error"))
            return response["structuredContent"]

        page = call("search_patients", query="DEMO-DM2-001")
        self.assertEqual(page["total"], 1)
        patient_id = page["items"][0]["id"]
        for name in sorted(names - {"search_patients"}):
            with self.subTest(name=name):
                arguments = {"patient_id": patient_id}
                if name == "get_observation_history":
                    arguments["code"] = "4548-4"
                data = call(name, **arguments)
                if "items" in data:
                    self.assertEqual(data["count"], len(data["items"]))
                    self.assertEqual(data["patient_id"], patient_id)
                    sources = data["items"]
                    if name == "get_patient_lab_trends":
                        sources = [obs for series in sources for obs in series["observations"]]
                    self.assertTrue(all("source_record_key" in row for row in sources))
        summary = call("get_patient_summary", patient_id=patient_id)
        self.assertEqual(summary["patient"]["id"], patient_id)
        self.assertTrue(all(row["status"] in {"PENDING", "SCHEDULED", "IN_PROGRESS"}
                            for row in summary["open_exam_orders"]["items"]))
        history = call("get_observation_history", patient_id=patient_id, code="4548-4")
        timestamps = [row["observed_at"] for row in history["items"]]
        self.assertGreater(len(timestamps), 0)
        self.assertEqual(timestamps, sorted(timestamps))
        labs = call("get_lab_results", patient_id=patient_id)
        self.assertTrue(all(row["category"] == "laboratory" for row in labs["items"]))
        trends = call("get_patient_lab_trends", patient_id=patient_id, code="4548-4", code_system="LOINC")
        a1c = trends["items"][0]
        self.assertEqual(
            (a1c["trend"], a1c["absolute_difference"], a1c["signed_change"],
             a1c["relative_change_pct"]),
            ("decreasing", "0.6", "-0.6", "-8.45"),
        )
        empty = call("get_lab_results", patient_id=patient_id, offset=99999)
        self.assertGreater(empty["total"], 0)
        self.assertEqual(empty["items"], [])
        self.assertFalse(empty["has_more"])
        for fields, code in [
            ({"limit": 101}, "INVALID_ARGUMENT"),
            ({"date_from": "2026-12-01", "date_to": "2026-01-01"}, "INVALID_ARGUMENT"),
            ({"patient_id": "00000000-0000-0000-0000-000000000000"}, "PATIENT_NOT_FOUND"),
        ]:
            response = request("tools/call", {"name": "get_lab_results",
                               "arguments": {"patient_id": patient_id, **fields}})
            self.assertTrue(response["isError"])
            self.assertEqual(response["structuredContent"]["error"]["code"], code)

    def test_database_unavailable(self):
        request = self.connect("-e", "PGHOST=127.0.0.1")
        result = request("tools/call", {"name": "search_patients", "arguments": {"query": "DEMO"}})
        self.assertTrue(result["isError"])
        self.assertEqual(result["structuredContent"], {"error": {"code": "DATABASE_UNAVAILABLE"}})

    def test_restricted_scope(self):
        request = self.connect("-e", "MCP_PATIENT_SCOPE=")
        def call(name, args):
            return request("tools/call", {"name": name, "arguments": args})["structuredContent"]
        self.assertEqual(call("search_patients", {"query": "DEMO"})["total"], 0)
        denied = call("get_patient", {"patient_id": "c69f58a6-39c0-5bdf-a174-54a3e9a7723a"})
        self.assertEqual(denied["error"]["code"], "ACCESS_DENIED")


if __name__ == "__main__":
    unittest.main()
