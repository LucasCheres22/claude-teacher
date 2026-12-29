"""Verificação de cobertura e de perda de contexto de um pacote gerado.

Duas entradas:

- `check_pack(source, out_dir)`: roda o mesmo pipeline de `pack` sobre a fonte
  (to_markdown + normalize) e confere a pasta de saída contra ele.
- `verify_folder(out_dir)`: confere só a pasta (índice, seções, llms.txt), para
  pacotes feitos em outro lugar.

Comparação de linhas (check 1): a referência é o texto *normalizado*, ou seja,
exatamente o que `pack` escreve. Assim, o que `normalize` remove (espaços no fim
de linha, linhas em branco repetidas) não conta como perda, e um hífen de quebra
de linha ("conheci-" + "mento") é comparado já como "conhecimento". Linhas só de
marcação não são comparadas: cabeçalhos (`#`), comentários HTML (`<!-- p:3 -->`)
e separadores de tabela. Antes de comparar, espaços são colapsados nos dois lados.
Limitação conhecida: se `segment` cortar uma linha no meio de uma palavra (texto
sem espaços longo), a junção entre arquivos vira espaço e a linha aparece como
ausente.

Contagem de palavras (check 2): o INDEX.md soma `Section.word_count` de cada
seção, que conta o corpo sem o H1 gerado. Aqui conta-se o arquivo sem a primeira
linha `# título` e sem comentários `<!-- ... -->`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from claude_teacher.ingest import to_markdown
from claude_teacher.normalize import normalize

_GENERATED = re.compile(r"^\d{2}-.*\.md$")
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_INDEX_ENTRY = re.compile(
    r"^- \[(?P<title>.*?)\]\((?P<file>[^)\s]+)\)\s*·\s*(?P<words>\d+)\s+palavras",
    re.MULTILINE,
)
_LLMS_ENTRY = re.compile(r"^- \[(?P<title>.*?)\]\((?P<file>[^)\s]+)\)", re.MULTILINE)
_TABLE_SEPARATOR = re.compile(r"^[\s|:\-]+$")
_MAX_MISSING = 20


@dataclass
class CoverageReport:
    ok: bool
    missing_lines: list[str] = field(default_factory=list)
    index_word_total: int = 0
    sections_word_total: int = 0
    sections_listed: int = 0
    sections_on_disk: int = 0
    problems: list[str] = field(default_factory=list)


def check_pack(
    source_path: str | Path, out_dir: str | Path, backend: str = "auto"
) -> CoverageReport:
    """Confere a pasta `out_dir` contra o conteúdo de `source_path`."""
    text = normalize(to_markdown(Path(source_path), backend=backend))
    out = Path(out_dir)
    report = _check_folder(out)
    if not out.is_dir():
        return report

    report.missing_lines = _missing_lines(text, _section_files(out))
    report.ok = _is_ok(report)
    return report


def verify_folder(out_dir: str | Path) -> CoverageReport:
    """Confere índice, contagem de palavras, seções e llms.txt, sem a fonte."""
    out = Path(out_dir)
    report = _check_folder(out)
    report.ok = _is_ok(report)
    return report


def _check_folder(out: Path) -> CoverageReport:
    report = CoverageReport(ok=False)
    if not out.is_dir():
        report.problems.append(f"Pasta de saída não existe: {out}")
        return report

    on_disk = sorted(p.name for p in out.iterdir() if p.is_file() and _GENERATED.match(p.name))
    report.sections_on_disk = len(on_disk)

    index_path = out / "INDEX.md"
    if not index_path.is_file():
        report.problems.append("INDEX.md não encontrado")
        listed: list[str] = []
    else:
        entries = list(_INDEX_ENTRY.finditer(index_path.read_text(encoding="utf-8")))
        listed = [m.group("file") for m in entries]
        report.index_word_total = sum(int(m.group("words")) for m in entries)
        report.sections_listed = len(listed)

    # Check 2: soma de palavras do INDEX contra os arquivos de seção.
    report.sections_word_total = sum(_section_word_count(out / name) for name in on_disk)
    if index_path.is_file() and report.index_word_total != report.sections_word_total:
        report.problems.append(
            f"Contagem de palavras diverge: INDEX.md soma {report.index_word_total}, "
            f"seções somam {report.sections_word_total}"
        )

    # Check 3: seções listadas existem e seções em disco estão listadas.
    for name in listed:
        if not (out / name).is_file():
            report.problems.append(f"Seção listada no INDEX.md não existe: {name}")
    for name in on_disk:
        if name not in listed:
            report.problems.append(f"Arquivo de seção órfão (não está no INDEX.md): {name}")

    # Check 4: llms.txt lista as mesmas seções que o INDEX.md.
    llms_path = out / "llms.txt"
    if not llms_path.is_file():
        report.problems.append("llms.txt não encontrado")
    else:
        llms_files = [m.group("file") for m in _LLMS_ENTRY.finditer(llms_path.read_text(encoding="utf-8"))]
        if sorted(llms_files) != sorted(listed):
            only_llms = sorted(set(llms_files) - set(listed))
            only_index = sorted(set(listed) - set(llms_files))
            report.problems.append(
                "llms.txt e INDEX.md listam seções diferentes"
                f" (só em llms.txt: {only_llms or '-'}; só em INDEX.md: {only_index or '-'})"
            )
    return report


def _section_files(out: Path) -> list[Path]:
    return [p for p in sorted(out.iterdir()) if p.is_file() and _GENERATED.match(p.name)]


def _section_word_count(path: Path) -> int:
    if not path.is_file():
        return 0
    lines = path.read_text(encoding="utf-8").split("\n")
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    body = _COMMENT.sub("", "\n".join(lines))
    return len(body.split())


def _collapse(value: str) -> str:
    return " ".join(value.split())


def _is_markup_only(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    if stripped.startswith("#") or stripped.startswith("<!--"):
        return True
    return bool(_TABLE_SEPARATOR.match(stripped))


def _missing_lines(text: str, section_files: list[Path]) -> list[str]:
    """Linhas do texto normalizado que não aparecem nos arquivos de seção."""
    haystack = " ".join(
        _collapse(p.read_text(encoding="utf-8")) for p in section_files
    )
    missing: list[str] = []
    for line in text.split("\n"):
        if _is_markup_only(line):
            continue
        needle = _collapse(line)
        if needle and needle not in haystack:
            missing.append(needle)
            if len(missing) == _MAX_MISSING:
                break
    return missing


def _is_ok(report: CoverageReport) -> bool:
    return not report.missing_lines and not report.problems
