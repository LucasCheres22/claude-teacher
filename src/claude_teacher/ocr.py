"""OCR opcional para PDFs digitalizados (imagens sem texto extraível).

O OCR usa programas externos, que não são instalados pelo pip:

- OCRmyPDF (https://ocrmypdf.readthedocs.io), que precisa do Tesseract OCR
  instalado no sistema (https://github.com/tesseract-ocr/tesseract).

Este módulo usa apenas a biblioteca padrão para chamar esses programas e
nunca executa comandos via shell. O pdfminer (já dependência do projeto) é
usado apenas para detectar se um PDF precisa de OCR.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from pdfminer.high_level import extract_text

OCR_LANGUAGES = "por+eng"
OCR_TIMEOUT_SECONDS = 3600
SAMPLE_PAGES = [0, 1, 2]
MIN_TEXT_CHARS = 20

INSTALL_HINT = (
    "O OCR de PDFs digitalizados requer o programa 'ocrmypdf' (projeto OCRmyPDF), "
    "que não pode ser instalado pelo pip sozinho. Instale-o pelo gerenciador de "
    "pacotes do seu sistema ou pela documentação oficial do OCRmyPDF, e garanta que "
    "o Tesseract OCR também esteja instalado e disponível no PATH."
)


def find_ocr_engine() -> str | None:
    """Retorna "ocrmypdf" se o programa estiver no PATH, senão None."""
    return "ocrmypdf" if shutil.which("ocrmypdf") else None


def tesseract_available() -> bool:
    """Indica se o binário do Tesseract está no PATH."""
    return shutil.which("tesseract") is not None


def _tail(text: str, lines: int = 20) -> str:
    return "\n".join(text.strip().splitlines()[-lines:])


def ocr_pdf(source: str | Path, output: str | Path) -> Path:
    """Gera uma cópia pesquisável de ``source`` em ``output`` usando OCRmyPDF.

    O arquivo de origem nunca é modificado. Levanta RuntimeError com mensagem
    em português se o programa não existir, se a execução falhar ou exceder o
    tempo limite, ou se ``output`` for o mesmo caminho que ``source``.
    """
    source_path = Path(source)
    output_path = Path(output)

    if source_path.resolve() == output_path.resolve():
        raise RuntimeError(
            "O arquivo de saída do OCR não pode ser o mesmo que o arquivo de origem; "
            "o original não será sobrescrito. Escolha outro caminho de saída."
        )

    engine = find_ocr_engine()
    if engine is None:
        raise RuntimeError(INSTALL_HINT)

    command = [
        engine,
        "--language",
        OCR_LANGUAGES,
        "--skip-text",
        "--output-type",
        "pdf",
        str(source_path),
        str(output_path),
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=OCR_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"O OCR excedeu o tempo limite de {OCR_TIMEOUT_SECONDS} segundos "
            f"para '{source_path.name}'."
        ) from exc

    if result.returncode != 0:
        details = _tail(result.stderr or "") or "(sem saída de erro)"
        raise RuntimeError(
            f"Falha ao executar o OCR em '{source_path.name}' "
            f"(código de saída {result.returncode}). "
            f"Últimas linhas do erro:\n{details}"
        )

    return output_path


def needs_ocr(pdf_path: str | Path) -> bool:
    """True quando o PDF não tem texto extraível nas primeiras páginas.

    Analisa apenas as três primeiras páginas. Menos de 20 caracteres que não
    sejam espaços é considerado sem texto (digitalizado).
    """
    text = extract_text(str(pdf_path), page_numbers=SAMPLE_PAGES)
    non_space = sum(1 for ch in text if not ch.isspace())
    return non_space < MIN_TEXT_CHARS
