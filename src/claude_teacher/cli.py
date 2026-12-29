"""Interface de linha de comando: `claude-teacher pack SOURCE -o OUT`."""

from __future__ import annotations

import argparse
import sys

from claude_teacher.ingest import BACKENDS
from claude_teacher.pack import pack


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="claude-teacher",
        description="Compacta fontes longas em Markdown legível para IA.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("pack", help="gera o pacote de Markdown a partir de uma fonte")
    p.add_argument("source", help="arquivo de entrada (.md, .txt, .pdf, .docx, ...)")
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

    args = parser.parse_args(argv)
    try:
        out = pack(
            args.source,
            args.out,
            title=args.title,
            backend=args.backend,
            max_level=args.max_level,
            max_chars=args.max_chars,
            min_words=args.min_words,
            condense_ratio=args.condense,
            provider=args.provider,
        )
    except (FileNotFoundError, ImportError, ValueError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1

    print(f"Pacote gerado em: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
