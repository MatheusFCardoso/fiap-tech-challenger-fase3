import os
import unittest
from concurrent.futures import Future
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import httpx

from lab import mcp_client, session
from lab.budget import check_budget, tokenizer
from lab.comparison import prepare, run_case
from lab.context import retrieve
from lab.contracts import DEFAULTS, LabError, generated_text, repeated, validate
from lab.huggingface import Endpoint


class ContractTests(unittest.TestCase):
    def test_parameter_validation(self):
        validate(DEFAULTS)
        sampling = dict(DEFAULTS, do_sample=True, temperature=.7, top_p=.95, top_k=20)
        validate(sampling)
        for params in [dict(DEFAULTS, top_p=.9), dict(DEFAULTS, max_new_tokens=True),
                       dict(DEFAULTS, max_new_tokens=513), dict(DEFAULTS, do_sample=1),
                       dict(sampling, top_p=float("nan")), dict(sampling, temperature=0)]:
            with self.subTest(params=params), self.assertRaises(LabError):
                validate(params)

    def test_confirmed_ranges(self):
        sampling = dict(DEFAULTS, do_sample=True, temperature=.7, top_p=.95, top_k=20)
        for key, lo, hi, below, above in [
                ("max_new_tokens", 1, 512, 0, 513), ("repetition_penalty", 1., 1.5, .99, 1.51),
                ("no_repeat_ngram_size", 0, 8, -1, 9), ("temperature", .1, 2., .09, 2.01),
                ("top_p", .05, 1., .04, 1.01), ("top_k", 0, 100, -1, 101)]:
            with self.subTest(key=key):
                for value in (lo, hi):
                    validate(dict(sampling, **{key: value}))
                for value in (below, above):
                    with self.assertRaises(LabError):
                        validate(dict(sampling, **{key: value}))

    def test_full_window_and_comparison(self):
        prompt = "Revisão do prontuário sintético."
        tokens = len(tokenizer().encode(prompt, add_special_tokens=False).ids)
        with patch.dict(os.environ, HF_HANDLER_OVERHEAD_TOKENS=str(2048 - tokens - 256)):
            self.assertEqual(check_budget(prompt, 256)[0], tokens)
            with self.assertRaisesRegex(LabError, "2049/2048"):
                check_budget(prompt, 257)
            with self.assertRaisesRegex(LabError, "Orçamento excedido"):
                prepare(prompt, DEFAULTS, {"registro": "nota " * 100}, True)
            with patch.object(Endpoint, "request") as post, self.assertRaises(LabError):
                Endpoint("unused", "unused").infer(prompt, dict(DEFAULTS, max_new_tokens=257))
            post.assert_not_called()

    def test_parsing_and_repetition(self):
        for body in [{"generated_text": " oi "}, [{"generated_text": "oi"}]]:
            self.assertEqual(generated_text(body), "oi")
        for body in [[], {}, {"generated_text": " "}, [{"error": "bad"}]]:
            with self.assertRaises(LabError):
                generated_text(body)
        self.assertTrue(repeated("uma sequência com oito palavras aparece neste teste. " * 3))
        self.assertFalse(repeated("resposta breve"))

    def test_patient_context(self):
        row = {"id": "p", "age": None, "full_name": "omit", "is_synthetic": True, "source_record_key": "seed"}
        empty = {"patient_id": "p", "total": 0, "items": [], "has_more": False}
        call = Mock(side_effect=[row, empty])
        ctx = retrieve(call, "p", ["Cadastro", "Anotações"], 3)
        self.assertEqual(ctx["get_patient"]["records"], [{"age": None, "source_record_key": "seed"}])
        self.assertEqual(ctx["get_patient_notes"]["records"], [])
        call.assert_called_with("get_patient_notes", {"patient_id": "p", "limit": 3})
        for wrong in [dict(row, id="other"), dict(row, is_synthetic=None)]:
            with self.assertRaises(LabError):
                retrieve(Mock(return_value=wrong), "p", ["Cadastro"], 1)

    def test_comparison(self):
        ctx = {"get_lab_results": {"records": [], "total": 0}}
        a, b = prepare("pergunta", DEFAULTS, ctx, True)
        self.assertEqual(a["inputs"], b["question"])
        self.assertEqual(a["parameters"], b["parameters"])
        self.assertEqual(b["sources"], list(ctx))
        self.assertIn("get_lab_results", b["inputs"])
        endpoint = Mock()
        endpoint.infer.side_effect = [LabError("Resposta vazia."), "resposta"]
        first, second = [run_case(endpoint, case) for case in (a, b)]
        self.assertEqual(first["event"]["estado"], "Resposta vazia.")
        self.assertEqual(second["answer"], "resposta")
        self.assertGreaterEqual(second["event"]["ms"], 0)

    def test_interrupt(self):
        future = Future()
        future.set_running_or_notify_cancel()
        entry = {"event": {}}
        state = SimpleNamespace(pending=[(future, entry)])
        with patch.object(session, "st", session_state=state):
            session.collect(stop=True)
        self.assertFalse(state.pending)
        self.assertTrue(future.running())
        self.assertIn("localmente", entry["event"]["estado"])


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.endpoint = Endpoint("https://test.endpoints.huggingface.cloud", "example")

    def test_endpoint_configuration(self):
        for url in ("https://huggingface.co/org/model", "http://test.endpoints.huggingface.cloud",
                    "https://test.endpoints.huggingface.cloud.evil.test"):
            with patch.dict(os.environ, HF_ENDPOINT_URL=url, HF_INFERENCE_TOKEN="example"), self.assertRaises(LabError):
                Endpoint.configured()

    @patch("lab.huggingface.httpx.Client")
    def test_v6(self, factory):
        client = factory.return_value.__enter__.return_value
        client.post.return_value = httpx.Response(200, json=[{"generated_text": "ok"}])
        self.assertEqual(self.endpoint.infer("teste", DEFAULTS), "ok")
        self.assertEqual(client.post.call_args.kwargs["json"], {"inputs": "teste", "parameters": DEFAULTS})
        self.assertEqual(client.post.call_count, 1)

    @patch("lab.huggingface.httpx.Client")
    def test_failure_states(self, factory):
        client = factory.return_value.__enter__.return_value
        for code, detail, status in [(401, "", "autenticação"), (503, "model loading", "inicialização"),
                                     (503, "endpoint is paused", "pausado"), (503, "", "indisponível"),
                                     (422, "", "inferência"), (200, "bad json", "JSON inválida")]:
            client.post.return_value = httpx.Response(code, text=detail)
            with self.assertRaisesRegex(LabError, status):
                self.endpoint.infer("teste", DEFAULTS)
        for error, label in [(httpx.ReadTimeout(""), "esgotado"), (httpx.ConnectError(""), "indisponível")]:
            client.post.side_effect = error
            with self.assertRaisesRegex(LabError, label):
                self.endpoint.infer("teste", DEFAULTS)

    def test_mcp_errors(self):
        req = httpx.Request("POST", "http://mcp.test")
        auth = httpx.HTTPStatusError("", request=req, response=httpx.Response(403))
        for error, label in [(TimeoutError(), "esgotado"), (auth, "autenticação"), (OSError(), "indisponível")]:
            with patch.object(mcp_client, "exchange", AsyncMock(side_effect=ExceptionGroup("", [error]))):
                with self.assertRaisesRegex(LabError, label):
                    mcp_client.execute()
