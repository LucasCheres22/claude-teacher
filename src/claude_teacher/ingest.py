"""Conversão de fontes para Markdown.

- Textos puros (.md, .txt) são lidos direto.
- PDFs usam o conversor próprio (`pdf_layout`), que acha títulos pelo tamanho da fonte.
- Outros formatos (DOCX, PPTX, HTML...) usam MarkItDown, opcional.
"""

from __future__ import annotations

from pathlib import Path

from claude_teacher.pdf_layout import pdf_to_markdown

TEXT_SUFFIXES = {".md", ".markdown", ".txt"}
BACKENDS = ("auto", "pdfminer", "markitdown")


def to_markdown(source: str | Path, backend: str = "auto") -> str:
    """Retorna o conteúdo de `source` em Markdown."""
    path = Path(source)
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}")

    if backend not in BACKENDS:
        raise ValueError(f"Backend desconhecido: {backend!r}. Use um de {BACKENDS}.")

    suffix = path.suffix.lower()
    if suffix in TEXT_SUFFIXES:
        return path.read_text(encoding="utf-8")

    if suffix == ".pdf" and backend in ("auto", "pdfminer"):
        return pdf_to_markdown(path)

    return _markitdown(path)


def _markitdown(path: Path) -> str:
    try:
        from markitdown import MarkItDown
    except ImportError as exc:
        raise ImportError(
            "Para este formato, instale o conversor: pip install 'claude-teacher[office]'"
        ) from exc
    return MarkItDown().convert(str(path)).text_content
