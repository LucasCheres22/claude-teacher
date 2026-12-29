"""Limpeza do Markdown bruto: ruído de PDF sem tirar conteúdo.

Remove números de página, cabeçalhos e rodapés que se repetem, junta palavras
quebradas por hífen no fim da linha e colapsa linhas em branco excessivas.
"""

from __future__ import annotations

import re
from collections import Counter

_PAGE_NUMBER = re.compile(r"^\s*(?:p[áa]gina\s+)?\d+\s*(?:/\s*\d+)?\s*$", re.IGNORECASE)
_HYPHEN_BREAK = re.compile(r"([a-zà-ÿ])-\n([a-zà-ÿ])")
_MARKUP_START = ("#", "|", "-", "*", "+", ">", "`", "<")


def normalize(text: str, repeat_threshold: int = 5, max_repeat_len: int = 80) -> str:
    """Devolve o texto limpo, pronto para segmentação."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    lines = [line for line in lines if not _PAGE_NUMBER.match(line)]
    lines = _drop_running_headers(lines, repeat_threshold, max_repeat_len)

    text = "\n".join(lines)
    text = _HYPHEN_BREAK.sub(r"\1\2", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def _drop_running_headers(lines: list[str], threshold: int, max_len: int) -> list[str]:
    """Remove linhas curtas e idênticas que aparecem muitas vezes (cabeçalhos/rodapés).

    Linhas com sintaxe Markdown (títulos, tabelas, listas, código) nunca são removidas.
    """
    candidates = Counter(
        line.strip()
        for line in lines
        if 0 < len(line.strip()) <= max_len and not line.lstrip().startswith(_MARKUP_START)
    )
    repeated = {text for text, count in candidates.items() if count >= threshold}
    return [line for line in lines if line.strip() not in repeated]
