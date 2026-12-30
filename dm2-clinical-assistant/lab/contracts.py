import re
from collections import Counter

DEFAULTS = dict(max_new_tokens=512, repetition_penalty=1.05, no_repeat_ngram_size=0, do_sample=False)
# V6 revision 61759eac6955fa893574ab40d859dcd0f3d83939.
RANGES = {
    "max_new_tokens": (1, 512), "repetition_penalty": (1.0, 1.5),
    "no_repeat_ngram_size": (0, 8), "temperature": (0.1, 2.0),
    "top_p": (0.05, 1.0), "top_k": (0, 100),
}
SAMPLING = {"temperature", "top_p", "top_k"}


class LabError(Exception):
    """Safe operator-facing status. Never include credentials or raw HTTP bodies."""


def validate(parameters):
    sampling = parameters.get("do_sample")
    expected = set(DEFAULTS) | (SAMPLING if sampling else set())
    if type(sampling) is not bool or set(parameters) != expected:
        raise LabError("Conjunto de parâmetros incompatível com do_sample.")
    for name in expected - {"do_sample"}:
        low, high = RANGES[name]
        value = parameters[name]
        types = (int,) if type(low) is int else (float, int)
        if type(value) not in types or not low <= value <= high:
            raise LabError(f"Valor inválido para {name}.")


def generated_text(data):
    if isinstance(data, list) and len(data) == 1:
        data = data[0]
    if isinstance(data, dict) and data.get("error"):
        raise LabError("Falha de inferência informada pelo endpoint.")
    if not isinstance(data, dict) or not isinstance(data.get("generated_text"), str):
        raise LabError("Falha de inferência: formato sem generated_text válido.")
    value = data["generated_text"].strip()
    if not value:
        raise LabError("Resposta vazia.")
    return value


def repeated(text):
    words = re.findall(r"\w+", text.casefold())
    counts = Counter(tuple(words[i:i+8]) for i in range(len(words)-7))
    return any(n >= 3 for n in counts.values())
