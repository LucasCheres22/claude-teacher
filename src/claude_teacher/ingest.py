"""Conversão de fontes para Markdown.

Textos puros (.md, .txt) são lidos direto. Outros formatos passam por um
backend opcional: MarkItDown (leve, padrão) ou Docling (layout mais fiel).
"""

from __future__ import annotations

from pathlib import Path

TEXT_SUFFIXES = {".md", ".markdown", ".txt"}
BACKENDS = ("markitdown", "docling")


def to_markdown(source: str | Path, backend: str = "markitdown") -> str:
    """Retorna o conteúdo de `source` em Markdown."""
    path = Path(source)
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}")

    if path.suffix.lower() in TEXT_SUFFIXES:
        return path.read_text(encoding="utf-8")

    if backend == "markitdown":
        try:
            from markitdown import MarkItDown
        except ImportError as exc:
            raise ImportError(
                "Instale o suporte a PDF: pip install 'claude-teacher[pdf]'"
            ) from exc
        return MarkItDown().convert(str(path)).text_content

    if backend == "docling":
        try:
            from docling.document_converter import DocumentConverter
        except ImportError as exc:
            raise ImportError(
                "Instale o backend Docling: pip install 'claude-teacher[docling]'"
            ) from exc
        return DocumentConverter().convert(str(path)).document.export_to_markdown()

    raise ValueError(f"Backend desconhecido: {backend!r}. Use um de {BACKENDS}.")
