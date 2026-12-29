"""Contagem de tokens com tiktoken (MIT).

O tokenizer cl100k_base não é o do Claude. A contagem serve para comparar
tamanhos e medir a economia do pacote, não para cobrar ou garantir limites exatos.
Se o tokenizer não puder ser carregado (por exemplo, sem internet na primeira
execução), usa uma estimativa por palavras e avisa pelo `tokenizer_name()`.
"""

from __future__ import annotations

from functools import lru_cache

ENCODING_NAME = "cl100k_base"


@lru_cache(maxsize=1)
def _encoding():
    try:
        import tiktoken

        return tiktoken.get_encoding(ENCODING_NAME)
    except Exception:
        return None


def tokenizer_name() -> str:
    """Nome do método usado, para registrar no índice."""
    return ENCODING_NAME if _encoding() is not None else "estimativa por palavras"


def count_tokens(text: str) -> int:
    encoding = _encoding()
    if encoding is None:
        return round(len(text.split()) * 1.3)
    return len(encoding.encode(text, disallowed_special=()))
