"""Conversão de PDF para Markdown, sem modelos de machine learning.

Usa pdfminer.six (MIT). Para cada linha de texto, guarda o tamanho da fonte,
se está em negrito e a posição. A partir daí:

- títulos: linhas maiores que o corpo do texto, ou em negrito e curtas;
- cabeçalhos e rodapés: textos que se repetem em quase todas as páginas,
  com números normalizados (cabeçalho com "Página 3" conta como o mesmo);
- tabelas: três ou mais linhas seguidas com colunas alinhadas.

Limitações: colunas alinhadas sem serem tabelas (como texto em duas colunas)
podem ser lidas como tabela; a ordem de leitura segue a ordem do pdfminer.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from pdfminer.high_level import extract_pages
from pdfminer.layout import LTChar, LTTextContainer, LTTextLine, LTTextLineVertical
from pdfminer.pdfdocument import PDFEncryptionError, PDFPasswordIncorrect

HEADING_RATIO = 1.15  # fonte pelo menos 15% maior que o corpo vira título
TITLE_RATIO = 1.5  # título do documento: fonte 50% maior que o corpo, na primeira página
MAX_HEADING_CHARS = 120
MAX_RUNNING_CHARS = 120
TOP_MARGIN = 0.90  # cabeçalho: 10% superiores da página; rodapé: 10% inferiores
ROW_TOLERANCE = 2.0  # pontos de diferença vertical para estar na mesma linha da tabela
COLUMN_TOLERANCE = 8.0  # pontos de diferença horizontal para estar na mesma coluna
MIN_TABLE_ROWS = 3

_BOLD = re.compile(r"bold|black|heavy|semibold", re.IGNORECASE)
_NUMBERED = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+\S")
_PAGE_NUMBER = re.compile(r"^\s*(?:p[áa]gina\s+)?\d+\s*(?:/\s*\d+)?\s*$", re.IGNORECASE)


@dataclass
class _Line:
    page: int
    box: int
    text: str
    size: float
    bold: bool
    x0: float
    y0: float
    in_margin: bool  # no cabeçalho ou rodapé da página (única região que pode ser cabeçalho)


def pdf_to_markdown(path: str | Path) -> str:
    lines, n_pages = _read_lines(Path(path))
    if not lines:
        raise ValueError(
            "O PDF não tem texto extraível (pode ser escaneado). "
            "OCR não é suportado nesta versão: aplique OCR antes, por exemplo com OCRmyPDF."
        )
    lines = _drop_running_text(lines, n_pages)
    if not lines:
        return ""

    body = _body_size(lines)
    title_index = _title_index(lines, body)
    tables = _bordered_tables(Path(path), lines)
    used = {i for _, cells in tables.values() for i in cells}
    tables.update(_find_tables(lines, exclude=used))
    consumed = {i for _, cells in tables.values() for i in cells}

    blocks: list[str] = []
    buffer: list[str] = []
    last_key: tuple[int, int] | None = None
    last_page = 1  # a página 1 não recebe âncora: é o padrão para quem lê o texto

    def flush() -> None:
        if buffer:
            blocks.append("\n".join(buffer))
            buffer.clear()

    for index, line in enumerate(lines):
        if index in tables:
            flush()
            blocks.append(tables[index][0])
            continue
        if index in consumed:
            continue

        key = (line.page, line.box)
        if key != last_key:
            flush()
            last_key = key
        if line.page != last_page:
            flush()
            blocks.append(f"<!-- p:{line.page} -->")
            last_page = line.page

        if index == title_index:
            flush()
            blocks.append(f"# {line.text}")
            continue

        level = _heading_level(line, body)
        if level:
            flush()
            blocks.append(f"{'#' * level} {line.text}")
        else:
            buffer.append(line.text)
    flush()

    return "\n\n".join(blocks) + "\n"


def _read_lines(path: Path) -> tuple[list[_Line], int]:
    lines: list[_Line] = []
    n_pages = 0
    box = 0
    try:
        pages = list(extract_pages(str(path)))
    except PDFPasswordIncorrect as exc:
        raise ValueError("O PDF está protegido por senha; remova a proteção antes de converter.") from exc
    except PDFEncryptionError as exc:
        raise ValueError(f"O PDF usa criptografia que não é suportada: {exc}") from exc

    for page_number, page in enumerate(pages, start=1):
        n_pages = page_number
        height = float(page.height)
        for element in page:
            if not isinstance(element, LTTextContainer):
                continue
            box += 1
            for line in element:
                # Texto vertical (laterais de arXiv, por exemplo) vira letras soltas: ignorar.
                if not isinstance(line, LTTextLine) or isinstance(line, LTTextLineVertical):
                    continue
                chars = [c for c in line if isinstance(c, LTChar) and c.get_text().strip()]
                text = " ".join(line.get_text().split())
                # Uma letra sozinha é quase sempre ruído de layout, não título nem dado.
                if not chars or len(text) <= 1 or _PAGE_NUMBER.match(text):
                    continue
                lines.append(
                    _Line(
                        page=page_number,
                        box=box,
                        text=text,
                        size=max(round(c.size, 1) for c in chars),
                        bold=all(_BOLD.search(c.fontname) for c in chars),
                        x0=min(c.x0 for c in chars),
                        y0=line.y0,
                        in_margin=line.y0 >= height * TOP_MARGIN
                        or line.y0 <= height * (1 - TOP_MARGIN),
                    )
                )
    return lines, n_pages


def _key(text: str) -> str:
    """Chave de comparação exata (sem trocar números: "Questão 1" e "Questão 2" são diferentes)."""
    return " ".join(text.lower().split())


def _drop_running_text(lines: list[_Line], n_pages: int) -> list[_Line]:
    """Remove cabeçalhos e rodapés que aparecem em pelo menos metade das páginas."""
    if n_pages < 3:
        return lines

    pages_by_key: defaultdict[str, set[int]] = defaultdict(set)
    for line in lines:
        if line.in_margin and len(line.text) <= MAX_RUNNING_CHARS:
            pages_by_key[_key(line.text)].add(line.page)

    threshold = max(2, math.ceil(n_pages * 0.5))
    repeated = {key for key, pages in pages_by_key.items() if len(pages) >= threshold}
    return [
        line
        for line in lines
        if not (
            line.in_margin
            and len(line.text) <= MAX_RUNNING_CHARS
            and _key(line.text) in repeated
        )
    ]


def _body_size(lines: list[_Line]) -> float:
    """Tamanho mais comum do texto, ponderado pelo número de caracteres."""
    weights: Counter[float] = Counter()
    for line in lines:
        weights[line.size] += len(line.text)
    return weights.most_common(1)[0][0] if weights else 0.0


def _title_index(lines: list[_Line], body: float) -> int | None:
    """Índice da linha que é o título do documento: a maior fonte, na primeira página."""
    best: int | None = None
    for index, line in enumerate(lines):
        if line.page != 1 or len(line.text) > MAX_HEADING_CHARS:
            continue
        if body and line.size >= body * TITLE_RATIO:
            if best is None or line.size > lines[best].size:
                best = index
    return best


def _heading_level(line: _Line, body: float) -> int | None:
    if len(line.text) > MAX_HEADING_CHARS or line.text.endswith((".", ";")):
        return None
    if body and line.size >= body * HEADING_RATIO:
        return 2
    if line.bold:
        match = _NUMBERED.match(line.text)
        return 3 if match and "." in match.group(1) else 2
    return None


def _bordered_tables(path: Path, lines: list[_Line]) -> dict[int, tuple[str, list[int]]]:
    """Tabelas com linhas de grade, lidas pelo pdfplumber (estratégia 'lines').

    Só usamos esta estratégia: a de 'text' do pdfplumber confunde texto corrido com tabela.
    """
    import pdfplumber

    tables: dict[int, tuple[str, list[int]]] = {}
    with pdfplumber.open(path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            height = float(page.height)
            for table in page.find_tables(
                {"vertical_strategy": "lines", "horizontal_strategy": "lines"}
            ):
                rows = [
                    [_plain(cell) for cell in row] for row in (table.extract() or [])
                ]
                if len(rows) < 2 or max(len(r) for r in rows) < 2:
                    continue
                x0, top, x1, bottom = table.bbox
                y_low, y_high = height - bottom, height - top
                cells = [
                    i
                    for i, line in enumerate(lines)
                    if line.page == page_number
                    and x0 <= line.x0 <= x1
                    and y_low <= line.y0 <= y_high
                ]
                if cells:
                    tables[min(cells)] = (_table_markdown(rows), cells)
    return tables


def _plain(cell: str | None) -> str:
    return " ".join((cell or "").split())


def _find_tables(
    lines: list[_Line], exclude: set[int] | None = None
) -> dict[int, tuple[str, list[int]]]:
    """Acha tabelas sem bordas: linhas seguidas com colunas alinhadas.

    Retorna {índice da primeira linha da tabela: (markdown, índices das células)}.
    """
    exclude = exclude or set()
    tables: dict[int, tuple[str, list[int]]] = {}
    by_page: defaultdict[int, list[int]] = defaultdict(list)
    for index, line in enumerate(lines):
        if index not in exclude:
            by_page[line.page].append(index)

    for indices in by_page.values():
        rows = _group_rows(lines, indices)
        i = 0
        while i < len(rows):
            j = i
            if len(rows[i]) >= 2:
                while j + 1 < len(rows) and _aligned(lines, rows[j], rows[j + 1]):
                    j += 1
            if j - i + 1 >= MIN_TABLE_ROWS:
                table_rows = rows[i : j + 1]
                cells = [index for row in table_rows for index in row]
                texts = [[lines[index].text for index in row] for row in table_rows]
                tables[min(cells)] = (_table_markdown(texts), cells)
                i = j + 1
            else:
                i += 1
    return tables


def _group_rows(lines: list[_Line], indices: list[int]) -> list[list[int]]:
    rows: list[list[int]] = []
    for index in sorted(indices, key=lambda i: -lines[i].y0):
        if rows and abs(lines[rows[-1][0]].y0 - lines[index].y0) <= ROW_TOLERANCE:
            rows[-1].append(index)
        else:
            rows.append([index])
    for row in rows:
        row.sort(key=lambda i: lines[i].x0)
    return rows


def _aligned(lines: list[_Line], row_a: list[int], row_b: list[int]) -> bool:
    if len(row_a) < 2 or len(row_a) != len(row_b):
        return False
    return all(
        abs(lines[a].x0 - lines[b].x0) <= COLUMN_TOLERANCE for a, b in zip(row_a, row_b)
    )


def _table_markdown(rows: list[list[str]]) -> str:
    width = max(len(row) for row in rows)
    padded = [[_cell(c) for c in row] + [""] * (width - len(row)) for row in rows]
    header = "| " + " | ".join(padded[0]) + " |"
    separator = "| " + " | ".join(["---"] * width) + " |"
    body = ["| " + " | ".join(row) + " |" for row in padded[1:]]
    return "\n".join([header, separator, *body])


def _cell(text: str) -> str:
    return text.replace("|", "\\|")
