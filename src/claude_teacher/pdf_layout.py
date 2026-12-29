"""Conversão de PDF para Markdown usando o tamanho da fonte para achar títulos.

Usa pdfminer.six (MIT), sem modelos de machine learning. O texto que a fonte
corpo predominante no documento vira parágrafo; linhas com fonte maior
viram títulos (`#` ou `##`). Não é tão preciso quanto um modelo de layout,
mas funciona em PDFs comuns de livros e apostilas sem PyTorch.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from pdfminer.high_level import extract_pages
from pdfminer.layout import LTChar, LTTextContainer, LTTextLine

HEADING_RATIO = 1.15  # fonte pelo menos 15% maior que o corpo vira título
LEVEL_ONE_RATIO = 1.5  # fonte 50% maior que o corpo vira título de nível 1
MAX_HEADING_CHARS = 120


def pdf_to_markdown(path: str | Path) -> str:
    lines = list(_iter_lines(Path(path)))
    if not lines:
        return ""

    body_size = _body_size(lines)
    paragraphs: list[str] = []
    buffer: list[str] = []

    def flush() -> None:
        if buffer:
            paragraphs.append("\n".join(buffer))
            buffer.clear()

    for box_id, text, size in lines:
        if box_id is None:  # separador de bloco
            flush()
            continue
        if _is_heading(text, size, body_size):
            flush()
            level = "#" if size >= body_size * LEVEL_ONE_RATIO else "##"
            paragraphs.append(f"{level} {text}")
        else:
            buffer.append(text)
    flush()

    return "\n\n".join(paragraphs) + "\n"


def _iter_lines(path: Path):
    """Gera (id_do_bloco, texto, tamanho_da_fonte). Um bloco nulo marca a quebra de bloco."""
    block = 0
    for page in extract_pages(str(path)):
        for element in page:
            if not isinstance(element, LTTextContainer):
                continue
            block += 1
            for line in element:
                if not isinstance(line, LTTextLine):
                    continue
                text = " ".join(line.get_text().split())
                if not text:
                    continue
                yield block, text, _line_size(line)
        block += 1
        yield None, "", 0.0


def _line_size(line: LTTextLine) -> float:
    sizes = Counter(
        round(char.size, 1)
        for char in line
        if isinstance(char, LTChar) and char.get_text().strip()
    )
    return max(sizes) if sizes else 0.0


def _body_size(lines: list[tuple]) -> float:
    """Tamanho mais comum do texto, ponderado pelo número de caracteres."""
    weights: Counter[float] = Counter()
    for block, text, size in lines:
        if block is not None:
            weights[size] += len(text)
    return weights.most_common(1)[0][0] if weights else 0.0


def _is_heading(text: str, size: float, body_size: float) -> bool:
    return (
        body_size > 0
        and size >= body_size * HEADING_RATIO
        and len(text) <= MAX_HEADING_CHARS
    )
