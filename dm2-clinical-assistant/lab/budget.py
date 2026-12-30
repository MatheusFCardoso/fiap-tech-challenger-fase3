import os
import sys
from functools import lru_cache
from pathlib import Path

from tokenizers import Tokenizer

from .contracts import LabError

TOTAL_TOKENS = 2048


@lru_cache(maxsize=1)
def tokenizer():
    path = Path(sys.prefix, "share", "clinical-lab", "tokenizer.json")
    try:
        model = Tokenizer.from_file(str(path))
    except Exception:
        raise LabError("Tokenizer indisponível. Execute install_tokenizer.py no ambiente da aplicação.") from None
    model.no_truncation()
    model.no_padding()
    return model


def check_budget(prompt, output_tokens):
    try:
        overhead = int(os.getenv("HF_HANDLER_OVERHEAD_TOKENS", "512"))
        if not 0 < overhead < TOTAL_TOKENS:
            raise ValueError
    except ValueError:
        raise LabError("Reserva de tokens do handler inválida.") from None
    used = len(tokenizer().encode(prompt, add_special_tokens=False).ids)
    total = used + overhead + output_tokens
    if total > TOTAL_TOKENS:
        raise LabError(f"Orçamento excedido ({total}/{TOTAL_TOKENS} tokens): {used} de entrada, "
                       f"{overhead} reservados ao handler e {output_tokens} à saída. "
                       "Reduza a pergunta, as fontes, os registros ou max_new_tokens.")
    return used, overhead
