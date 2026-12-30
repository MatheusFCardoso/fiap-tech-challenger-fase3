import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app.py"


class InterfaceTests(unittest.TestCase):
    @patch("lab.huggingface.Endpoint.request", side_effect=AssertionError("automatic HF request"))
    @patch("lab.mcp_client.execute", side_effect=AssertionError("automatic MCP request"))
    def test_navigation_is_offline(self, mcp, hf):
        app = AppTest.from_file(str(APP), default_timeout=10).run()
        for page in app.sidebar.radio[0].options:
            app.sidebar.radio[0].set_value(page).run()
            self.assertFalse(app.exception, page)
            self.assertTrue(any("Sem validação clínica" in e.value for e in app.info))
        mcp.assert_not_called()
        hf.assert_not_called()

    @patch("lab.huggingface.Endpoint.request")
    def test_generation_controls_and_budget(self, request):
        app = AppTest.from_file(str(APP), default_timeout=10).run()
        app.sidebar.radio[0].set_value("Análise clínica").run()
        controls = {w.label: w for w in app.number_input}
        for key in ("temperature", "top_p", "top_k"):
            self.assertTrue(controls[key].disabled)
        app.checkbox[0].check().run()
        for widget in app.number_input:
            if widget.label in {"temperature", "top_p", "top_k"}:
                self.assertFalse(widget.disabled)
        settings = {w.label: w for w in app.number_input}
        settings["max_new_tokens"].set_value(512)
        settings["temperature"].set_value(2.0)
        settings["top_p"].set_value(.05)
        settings["top_k"].set_value(0)
        app.text_area[0].set_value(" nota" * 2100).run()
        self.assertTrue(any("Orçamento excedido" in w.value for w in app.warning))
        self.assertTrue(next(w for w in app.button if w.label == "Enviar inferência").disabled)
        self.assertFalse(app.exception)
        request.assert_not_called()

    @patch("lab.mcp_client.execute")
    def test_discovery_call_and_copy(self, execute):
        execute.side_effect = [[{"name": "search_patients", "description": "Pesquisa",
                                 "inputSchema": {"required": ["query"]}}], {"total": 0, "items": []}]
        app = AppTest.from_file(str(APP), default_timeout=10).run()
        app.sidebar.radio[0].set_value("Análise clínica").run()
        app.button[0].click().run()
        app.button[1].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(execute.call_count, 2)
        self.assertIn('"items": []', app.code[0].value)

    @patch("lab.huggingface.Endpoint.configured")
    @patch("lab.mcp_client.execute")
    def test_confirm_each_pair(self, execute, configured):
        execute.side_effect = [{"items": [{"id": "p", "full_name": "Demo", "medical_record_number": "001"}]},
                               {"patient_id": "p", "total": 0, "items": [], "has_more": False}]
        configured.return_value.infer.return_value = "simulada"
        app = AppTest.from_file(str(APP), default_timeout=10).run()
        app.sidebar.radio[0].set_value("Comparações").run()
        app.text_input[0].set_value("Demo")
        def click(label):
            next(b for b in app.button if b.label == label).click().run()
            self.assertFalse(app.exception)
        click("Pesquisar pacientes")
        click("Recuperar contexto MCP")
        app.text_area[0].set_value("Pergunta").run()
        click("Revisar comparação")
        configured.return_value.infer.assert_not_called()
        click("Confirmar e enviar as duas chamadas")
        app.run()
        self.assertEqual(configured.return_value.infer.call_count, 2)
        click("Revisar comparação")
        self.assertEqual(configured.return_value.infer.call_count, 2)
