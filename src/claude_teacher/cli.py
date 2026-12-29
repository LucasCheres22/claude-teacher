"""Interface de linha de comando.

    claude-teacher pack SOURCE -o OUT      gera o pacote (ou PATTERNS.md para CSV/SQLite)
    claude-teacher verify SOURCE OUT       confere se nenhum conteúdo se perdeu
    claude-teacher verify-folder OUT       confere um pacote sem a fonte
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from claude_teacher.data_profile import profile_csv, profile_sqlite, profile_to_markdown
from claude_teacher.ingest import BACKENDS
from claude_teacher.ocr import needs_ocr, ocr_pdf
from claude_teacher.pack import pack
from claude_teacher.verify import CoverageReport, check_pack, verify_folder

CSV_SUFFIXES = {".csv", ".tsv"}
SQLITE_SUFFIXES = {".db", ".sqlite", ".sqlite3"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="claude-teacher",
        description="Compacta fontes longas em Markdown legível para IA.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("pack", help="gera o pacote de Markdown a partir de uma fonte")
    p.add_argument("source", help="arquivo de entrada (.md, .txt, .pdf, .docx, .csv, .db ...)")
    p.add_argument("-o", "--out", required=True, help="pasta de saída")
    p.add_argument("--title", help="título do documento (padrão: primeiro título H1)")
    p.add_argument("--backend", choices=BACKENDS, default="auto")
    p.add_argument("--max-level", type=int, default=2, help="nível máximo de título que divide seções")
    p.add_argument("--max-chars", type=int, default=6000, help="tamanho máximo de cada arquivo")
    p.add_argument(
        "--min-words",
        type=int,
        default=30,
        help="seções menores que isso viram subtítulo da seção anterior (0 desliga)",
    )
    p.add_argument(
        "--condense",
        type=float,
        metavar="RATIO",
        help="gera CORE.md mantendo essa fração de frases por seção (ex.: 0.3)",
    )
    p.add_argument(
        "--provider",
        choices=("extractive", "claude"),
        default="extractive",
        help="extractive (padrão, sem rede) ou claude (usa a API da Anthropic, paga)",
    )
    p.add_argument(
        "--ocr",
        action="store_true",
        help="se o PDF não tiver texto, roda OCRmyPDF antes (precisa estar instalado)",
    )

    v = sub.add_parser("verify", help="confere se o pacote preserva o conteúdo da fonte")
    v.add_argument("source")
    v.add_argument("out")
    v.add_argument("--backend", choices=BACKENDS, default="auto")

    vf = sub.add_parser("verify-folder", help="confere um pacote sem a fonte")
    vf.add_argument("out")

    args = parser.parse_args(argv)
    try:
        if args.command == "pack":
            return _pack(args)
        if args.command == "verify":
            return _print_report(check_pack(args.source, args.out, backend=args.backend))
        return _print_report(verify_folder(args.out))
    except (FileNotFoundError, ImportError, ValueError, RuntimeError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1


def _pack(args: argparse.Namespace) -> int:
    source = Path(args.source)
    suffix = source.suffix.lower()

    if suffix in CSV_SUFFIXES or suffix in SQLITE_SUFFIXES:
        profile = profile_csv(source) if suffix in CSV_SUFFIXES else profile_sqlite(source)
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "PATTERNS.md").write_text(profile_to_markdown(profile), encoding="utf-8")
        print(f"Perfil de dados gerado em: {out / 'PATTERNS.md'}")
        return 0

    if suffix == ".pdf" and args.ocr and needs_ocr(source):
        ocr_output = source.with_name(f"{source.stem}-ocr.pdf")
        print(f"O PDF não tem texto. Rodando OCR em: {ocr_output}")
        source = ocr_pdf(source, ocr_output)

    out = pack(
        source,
        args.out,
        title=args.title,
        backend=args.backend,
        max_level=args.max_level,
        max_chars=args.max_chars,
        min_words=args.min_words,
        condense_ratio=args.condense,
        provider=args.provider,
    )
    print(f"Pacote gerado em: {out}")
    return 0


def _print_report(report: CoverageReport) -> int:
    if report.ok:
        print("OK: nenhum conteúdo perdido e pacote consistente.")
    else:
        print("Problemas encontrados:")
        for problem in report.problems:
            print(f"  - {problem}")
        for line in report.missing_lines:
            print(f"  - linha ausente no pacote: {line}")
    print(f"Palavras no índice: {report.index_word_total} · nas seções: {report.sections_word_total}")
    print(f"Seções: {report.sections_listed} listadas, {report.sections_on_disk} no disco.")
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
