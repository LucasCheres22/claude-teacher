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
from claude_teacher.tokens import count_tokens, tokenizer_name

BENCH_DIR = Path(__file__).resolve().parent
CORPUS_DIR = BENCH_DIR / "corpus"
MANIFEST_PATH = CORPUS_DIR / "manifest.json"
RESULTS_DIR = BENCH_DIR / "results"
LATEST_PATH = RESULTS_DIR / "latest.md"

SHORT_SECTION_WORDS = 30
_HEADING = re.compile(r"^#{1,6}\s+\S", re.MULTILINE)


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
    return row


def render_table(rows: list[Row]) -> str:
    header = (
        "| Arquivo | Palavras (fonte) | Tokens (fonte) | Seções | Seções < 30 palavras "
        "| Tokens do índice | Tokens do pacote | Razão do pacote (pacote / fonte) | Tempo (s) | Títulos encontrados |"
    )
    lines = [
        f"Tokenizer: {tokenizer_name()}",
        "",
        header,
        "|" + "---|" * 9,
    ]
    for r in rows:
        if r.error:
            lines.append(f"| {r.file} | ERRO: {r.error} | | | | | | | |")
            continue
        lines.append(
            f"| {r.file} | {r.source_words} | {r.source_tokens} | {r.sections} "
            f"| {r.short_sections} | {r.index_tokens} | {r.package_tokens} | {r.compression:.2%} "
            f"| {r.seconds:.2f} | {r.headings} |"
        )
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
