import unittest
from unittest.mock import Mock, patch

from lab.review import decide, pending_review
from lab.contracts import DEFAULTS
from lab.workflow import build_graph, run_contextual_analysis, select_authorized_tools, validate_analysis


class WorkflowTests(unittest.TestCase):
    def test_graph_has_isolated_automated_nodes(self):
        graph = build_graph()
        self.assertIn("select_authorized_tools", graph.nodes)
        self.assertIn("retrieve_patient_context", graph.nodes)
        self.assertIn("infer_qwen", graph.nodes)
        self.assertIn("forward_to_human_review", graph.nodes)

    def test_only_known_sources_are_authorized(self):
        self.assertEqual(
            select_authorized_tools({"sections": ["Resultados laboratoriais"]})["authorized_tools"],
            ["get_lab_results"],
        )
        with self.assertRaises(Exception):
            select_authorized_tools({"sections": ["Fonte inexistente"]})

    def test_validation_warning_does_not_approve_answer(self):
        state = {"qwen_answer": "Considere uma prescrição imediata.", "refined_answer": None}
        self.assertTrue(validate_analysis(state)["validation_warnings"])
        review = pending_review("Resposta original", "Resposta revisada", question="HbA1c")
        self.assertEqual(review["status"], "Pendente de revisão")
        self.assertIsNone(review["reviewer"])

    def test_human_decision_records_identity_date_and_change(self):
        review = pending_review("Resposta")
        decide(review, "Revisão solicitada", "Dra. Ana", "Adicionar fonte")
        self.assertEqual(review["status"], "Revisão solicitada")
        self.assertEqual(review["reviewer"], "Dra. Ana")
        self.assertTrue(review["reviewed_at"])
        self.assertEqual(review["changes"][0]["by"], "Dra. Ana")

    def test_contextual_flow_retrieves_and_forwards_to_review(self):
        class Encoding:
            ids = [1, 2, 3]

        class Tokenizer:
            def encode(self, *_args, **_kwargs):
                return Encoding()

        endpoint = Mock()
        endpoint.infer.return_value = "Resposta especializada sintética."
        call = Mock(return_value={"patient_id": "p", "total": 0, "items": [], "has_more": False})
        with patch("lab.budget.tokenizer", return_value=Tokenizer()), patch.dict(
                "os.environ", {"HF_HANDLER_OVERHEAD_TOKENS": "10"}, clear=False):
            result = run_contextual_analysis(
                question="Avalie HbA1c", patient_id="p", sections=["Resultados laboratoriais"],
                limit=3, parameters=DEFAULTS, call=call, endpoint=endpoint,
            )
        self.assertEqual(result["qwen_answer"], "Resposta especializada sintética.")
        self.assertEqual(result["review"]["status"], "Pendente de revisão")
        call.assert_called_once_with("get_lab_results", {"patient_id": "p", "limit": 3})


if __name__ == "__main__":
    unittest.main()
