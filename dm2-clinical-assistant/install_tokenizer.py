"""Install the public adapter tokenizer into the active Python environment."""
import hashlib
import sys
from pathlib import Path
from urllib.request import urlopen

URL = "https://huggingface.co/MatheusCardoso/qwen3-4b-dm2-academic-qlora-v5/resolve/main/tokenizer.json"
DIGEST = "476870a1f2fb6f6a2759a6ede2383bf9d5d738f17844563b65c91965b722ae09"


def main():
    with urlopen(URL, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise SystemExit("Tokenizer diferente da versão esperada.")
    target = Path(sys.prefix, "share", "clinical-lab", "tokenizer.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


if __name__ == "__main__":
    main()
