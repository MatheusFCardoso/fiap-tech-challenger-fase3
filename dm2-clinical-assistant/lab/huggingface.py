import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import httpx

from .budget import check_budget
from .contracts import LabError, generated_text, validate


@dataclass(frozen=True)
class Endpoint:
    url: str
    token: str = field(repr=False)

    @classmethod
    def configured(cls):
        url = os.getenv("HF_ENDPOINT_URL", "").strip().rstrip("/")
        token = os.getenv("HF_INFERENCE_TOKEN", "").strip()
        try:
            parts = urlsplit(url)
            port = parts.port
        except ValueError:
            raise LabError("URL do endpoint privado inválida.") from None
        if not (parts.scheme == "https" and parts.hostname and
                parts.hostname.endswith(".endpoints.huggingface.cloud") and port in (None, 443) and
                not (parts.username or parts.password or parts.query or parts.fragment)):
            raise LabError("Configure HF_ENDPOINT_URL com a URL HTTPS do endpoint privado Hugging Face.")
        if not token:
            raise LabError("Configure HF_INFERENCE_TOKEN.")
        return cls(url, token)

    def request(self, payload=None):
        try:
            with httpx.Client(timeout=90, follow_redirects=False) as client:
                headers = {"Authorization": f"Bearer {self.token}"}
                if payload is None:
                    response = client.get(self.url + "/health", headers=headers)
                else:
                    response = client.post(self.url, headers=headers, json=payload)
        except httpx.TimeoutException:
            raise LabError("Tempo de espera esgotado.") from None
        except httpx.RequestError:
            raise LabError("Conexão indisponível.") from None
        if not response.is_success:
            status = response.status_code
            detail = response.text.lower()
            if status in (401, 403):
                message = "Falha de autenticação ou permissão"
            elif any(word in detail for word in ("endpoint is paused", "endpoint paused", '"paused"')):
                message = "Endpoint pausado"
            elif status in (502, 503) and any(word in detail for word in ("loading", "initializing", "starting", "estimated_time")):
                message = "Endpoint em inicialização"
            elif status in (502, 503, 504):
                message = "Endpoint indisponível"
            elif payload is not None and status in (400, 413, 422):
                message = "Falha de inferência: o endpoint rejeitou a entrada ou os parâmetros"
            elif payload is None:
                message = "Falha na consulta de saúde"
            else:
                message = "Falha de inferência"
            raise LabError(f"{message} (HTTP {status}).")
        if payload is None:
            return "Disponível"
        try:
            return generated_text(response.json())
        except ValueError:
            raise LabError("Falha de inferência: resposta JSON inválida.") from None

    def infer(self, prompt, parameters):
        validate(parameters)
        check_budget(prompt, parameters['max_new_tokens'])
        return self.request({"inputs": prompt, "parameters": parameters})
