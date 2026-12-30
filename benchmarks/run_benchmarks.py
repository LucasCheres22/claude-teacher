"""Benchmark de compactação: mede o pacote gerado por `pack` para cada fonte do corpus.

Uso (a partir da raiz do repositório):
    PYTHONPATH=src .venv/bin/python benchmarks/run_benchmarks.py        (bash)
    PYTHONPATH=src .venv\\Scripts\\python.exe benchmarks\\run_benchmarks.py   (Windows)

Não usa dependências extras. Imprime uma tabela Markdown e a grava em
benchmarks/results/latest.md. Veja benchmarks/README.md para o significado
de cada métrica e o que ainda não é medido.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from claude_teacher.ingest import to_markdown
from claude_teacher.normalize import normalize
from claude_teacher.pack import pack
from claude_teacher.segment import segment
from claude_teacher.tokens import count_tokens, tokenizer_name

BENCH_DIR = Path(__file__).resolve().parent
CORPUS_DIR = BENCH_DIR / "corpus"
MANIFEST_PATH = CORPUS_DIR / "manifest.json"
RESULTS_DIR = BENCH_DIR / "results"
LATEST_PATH = RESULTS_DIR / "latest.md"

SHORT_SECTION_WORDS = 30
CONDENSE_RATIO = 0.3
KEY_TERMS = 50
_HEADING = re.compile(r"^#{1,6}\s+\S", re.MULTILINE)
_TERM = re.compile(r"[^\W\d_]{4,}")
_PAGE_MARK = re.compile(r"<!--\s*p:\d+\s*-->")
# palavras funcionais comuns (pt/en) que não dizem nada sobre o conteúdo
_STOP = {
    "para", "com", "uma", "que", "não", "dos", "das", "mais", "como", "também",
    "isso", "este", "esta", "esse", "essa", "sobre", "entre", "pelo", "pela",
    "quando", "onde", "seus", "suas", "muito", "ainda", "cada", "pode", "podem",
    "the", "and", "with", "that", "this", "from", "are", "for", "have", "which",
}


@dataclass
class Row:
    file: str
    source_words: int = 0
    source_tokens: int = 0
    sections: int = 0
    short_sections: int = 0
    index_tokens: int = 0
    package_tokens: int = 0
    compression: float = 0.0
    core_tokens: int = 0
    core_compression: float = 0.0
    retention: float = 0.0
    baseline_retention: float = 0.0
    late_retention: float = 0.0
    late_baseline: float = 0.0
    late_section_baseline: float = 0.0
    late_terms: int = 0
    seconds: float = 0.0
    headings: int = 0
    error: str = ""


def load_manifest() -> list[dict]:
    entries = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise ValueError("manifest.json deve conter uma lista de entradas")
    return entries


def measure_section_files(out: Path) -> tuple[int, int]:
    """Conta seções e seções com menos de SHORT_SECTION_WORDS palavras (sem o título)."""
    sections = sorted(out.glob("[0-9][0-9]-*.md"))
    short = 0
    for path in sections:
        lines = path.read_text(encoding="utf-8").split("\n", 1)
        body = lines[1] if len(lines) > 1 else ""
        if len(body.split()) < SHORT_SECTION_WORDS:
            short += 1
    return len(sections), short


def measure(entry: dict, corpus_dir: Path, tmp_root: Path) -> Row:
    source = (corpus_dir / entry["file"]).resolve()
    row = Row(file=entry["file"])

    normalized = normalize(to_markdown(source))
    row.source_words = len(normalized.split())
    row.source_tokens = count_tokens(normalized)
    row.headings = len(_HEADING.findall(normalized))

    with tempfile.TemporaryDirectory(dir=tmp_root) as tmp:
        out = Path(tmp) / "pacote"
        started = time.perf_counter()
        pack(source, out, title=entry.get("title"))
        row.seconds = time.perf_counter() - started

        row.sections, row.short_sections = measure_section_files(out)
        index_text = (out / "INDEX.md").read_text(encoding="utf-8")
        row.index_tokens = count_tokens(index_text)
        # pacote completo: índice + todas as seções + llms.txt (o que a IA realmente lê)
        package_text = "\n".join(
            p.read_text(encoding="utf-8") for p in sorted(out.glob("*.md")) + [out / "llms.txt"]
        )
        row.package_tokens = count_tokens(package_text)

    row.compression = row.package_tokens / row.source_tokens if row.source_tokens else 0.0
    measure_condensation(source, normalized, row, tmp_root, entry.get("title"))
    return row


def key_terms(text: str, limit: int = KEY_TERMS) -> list[str]:
    """Termos mais frequentes do texto, sem palavras funcionais."""
    counts: dict[str, int] = {}
    for word in _TERM.findall(_PAGE_MARK.sub(" ", text).lower()):
        if word not in _STOP:
            counts[word] = counts.get(word, 0) + 1
    return [w for w, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]


def late_terms(text: str, limit: int = KEY_TERMS) -> list[str]:
    """Termos-chave cuja primeira aparição fica depois dos 30% iniciais do texto.

    São os que uma linha de base de "começo do texto" não alcança por construção.
    """
    lower = text.lower()
    found = []
    for term in key_terms(text, limit=KEY_TERMS * 4):
        match = re.search(r"\b" + re.escape(term) + r"\b", lower)
        if match and match.start() / max(len(text), 1) > CONDENSE_RATIO:
            found.append(term)
    return found[:limit]


def section_lead(text: str) -> str:
    """Linha de base justa: os 30% iniciais de cada seção (mesma cota do CORE)."""
    parts = []
    for section in segment(text):
        words = section.body.split()
        parts.append(" ".join(words[: max(1, int(len(words) * CONDENSE_RATIO))]))
    return "\n".join(parts)


def coverage(terms: list[str], text: str) -> float:
    """Fração dos termos-chave que aparecem no texto (comparação por palavra inteira)."""
    if not terms:
        return 0.0
    present = set(_TERM.findall(text.lower()))
    return sum(1 for t in terms if t in present) / len(terms)


def measure_condensation(
    source: Path, normalized: str, row: Row, tmp_root: Path, title: str | None
) -> None:
    """Mede o CORE.md (condensação extrativa) e compara com uma linha de base.

    Retenção = fração dos termos-chave do documento que ainda aparecem no CORE.
    Linha de base = pegar os 30% iniciais do texto, sem escolher frases.
    Ambas são proxies: não dizem se o sentido foi preservado.
    """
    terms = key_terms(normalized)
    words = normalized.split()
    lead = " ".join(words[: max(1, int(len(words) * CONDENSE_RATIO))])
    row.baseline_retention = coverage(terms, lead)

    with tempfile.TemporaryDirectory(dir=tmp_root) as tmp:
        out = Path(tmp) / "condensado"
        pack(source, out, title=title, condense_ratio=CONDENSE_RATIO)
        core = (out / "CORE.md").read_text(encoding="utf-8")
    row.core_tokens = count_tokens(core)
    row.core_compression = row.core_tokens / row.source_tokens if row.source_tokens else 0.0
    row.retention = coverage(terms, core)

    late = late_terms(normalized)
    lead = " ".join(words[: max(1, int(len(words) * CONDENSE_RATIO))])
    row.late_terms = len(late)
    row.late_retention = coverage(late, core)
    row.late_baseline = coverage(late, lead)
    row.late_section_baseline = coverage(late, section_lead(normalized))


def render_table(rows: list[Row]) -> str:
    header = (
        "| Arquivo | Palavras (fonte) | Tokens (fonte) | Seções | Seções < 30 palavras "
        "| Tokens do índice | Tokens do pacote | Razão do pacote (pacote / fonte) | Tempo (s) | Títulos encontrados |"
    )
    condensed_header = (
        f"| Arquivo | Tokens do CORE ({CONDENSE_RATIO:.0%}) | Razão do CORE (CORE / fonte) "
        "| Retenção de termos-chave (CORE) | Retenção da linha de base (30% iniciais) "
        "| Termos tardios (n) | Retenção tardia (CORE) | Retenção tardia (30% iniciais) "
        "| Retenção tardia (30% iniciais por seção) |"
    )
    lines = [
        f"Tokenizer: {tokenizer_name()}",
        "",
        header,
        "|" + "---|" * 9,
        "",
        condensed_header,
        "|" + "---|" * 9,
    ]
    rows_main = []
    rows_core = []
    for r in rows:
        if r.error:
            rows_main.append(f"| {r.file} | ERRO: {r.error} | | | | | | | | |")
            rows_core.append(f"| {r.file} | ERRO: {r.error} | | | | | | | |")
            continue
        rows_main.append(
            f"| {r.file} | {r.source_words} | {r.source_tokens} | {r.sections} "
            f"| {r.short_sections} | {r.index_tokens} | {r.package_tokens} | {r.compression:.2%} "
            f"| {r.seconds:.2f} | {r.headings} |"
        )
        rows_core.append(
            f"| {r.file} | {r.core_tokens} | {r.core_compression:.2%} "
            f"| {r.retention:.0%} | {r.baseline_retention:.0%} "
            f"| {r.late_terms} | {r.late_retention:.0%} | {r.late_baseline:.0%} "
            f"| {r.late_section_baseline:.0%} |"
        )
    lines[4:4] = rows_main
    lines.extend(rows_core)
    return "\n".join(lines) + "\n"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    entries = load_manifest()
    RESULTS_DIR.mkdir(exist_ok=True)
    rows: list[Row] = []
    for entry in entries:
        try:
            rows.append(measure(entry, CORPUS_DIR, RESULTS_DIR))
        except Exception as exc:  # registra a falha na tabela e segue com as demais
            rows.append(Row(file=entry.get("file", "?"), error=str(exc).replace("|", "/")))

    table = render_table(rows)
    LATEST_PATH.write_text(table, encoding="utf-8")
    print(table, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
