"""Conversão de fontes para Markdown.

- Textos puros (.md, .txt) são lidos direto, com detecção simples de codificação.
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
        return read_text(path)

    if suffix == ".pdf" and backend in ("auto", "pdfminer"):
        return pdf_to_markdown(path)

    return _markitdown(path)


def read_text(path: Path) -> str:
    """Lê texto em UTF-8 (com ou sem BOM) ou, se não for UTF-8, em cp1252 e depois latin-1."""
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Não foi possível decodificar o arquivo: {path}")  # pragma: no cover


def _markitdown(path: Path) -> str:
    try:
        from markitdown import MarkItDown
    except ImportError as exc:
        raise ImportError(
            "Para este formato, instale o conversor: pip install 'claude-teacher[office]'"
        ) from exc
    return MarkItDown().convert(str(path)).text_content
