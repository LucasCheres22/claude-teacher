"""Gera o pacote de Markdown em camadas: índice, seções e llms.txt."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from claude_teacher.condense import ClaudeProvider, condense_sections
from claude_teacher.ingest import to_markdown
from claude_teacher.normalize import normalize
from claude_teacher.segment import Section, segment
from claude_teacher.tokens import count_tokens, tokenizer_name

_FIRST_H1 = re.compile(r"^#\s+(.*\S)\s*$", re.MULTILINE)
_GENERATED = re.compile(r"^\d{2}-.*\.md$")
_INDEX_FILES = ("INDEX.md", "llms.txt", "CORE.md")


def pack(
    source: str | Path,
    out_dir: str | Path,
    *,
    title: str | None = None,
    backend: str = "auto",
    max_level: int = 2,
    max_chars: int = 6000,
    min_words: int = 0,
    condense_ratio: float | None = None,
    provider: str = "extractive",
) -> Path:
    """Converte `source` em um pacote de Markdown dentro de `out_dir`.

    Arquivos gerados:
      - INDEX.md: mapa do documento, com links, palavras e tokens por seção.
      - NN-titulo.md: uma seção por arquivo, legível sozinha.
      - llms.txt: índice no formato llms.txt para ferramentas de IA.

    Antes de escrever, remove os arquivos gerados por uma execução anterior
    (NN-*.md, INDEX.md e llms.txt), para não deixar seções órfãs na pasta.
    """
    source = Path(source)
    out = Path(out_dir)

    text = normalize(to_markdown(source, backend=backend))
    found_title, text = _take_first_title(text)
    if not text.strip():
        raise ValueError(f"A fonte não tem texto utilizável: {source.name}")

    doc_title = title or found_title or source.stem
    sections = segment(text, max_level=max_level, max_chars=max_chars, min_words=min_words)

    out.mkdir(parents=True, exist_ok=True)
    _clean_previous_output(out)
    files = _write_sections(out, sections)
    _write_index(out, doc_title, source.name, sections, files)
    _write_llms_txt(out, doc_title, sections, files)
    if condense_ratio is not None:
        core_provider = None if provider == "extractive" else ClaudeProvider()
        core = condense_sections(sections, condense_ratio, core_provider)
        (out / "CORE.md").write_text(core, encoding="utf-8")
    return out


def _take_first_title(text: str) -> tuple[str | None, str]:
    """Separa o primeiro H1 (título do documento) do restante do texto."""
    match = _FIRST_H1.search(text)
    if not match:
        return None, text
    rest = (text[: match.start()] + text[match.end() :]).strip() + "\n"
    return match.group(1).strip(), rest


def _clean_previous_output(out: Path) -> None:
    for path in out.iterdir():
        if path.is_file() and (_GENERATED.match(path.name) or path.name in _INDEX_FILES):
            path.unlink()


def _slugify(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_value.lower()).strip("-")
    return slug[:60] or "secao"


def _write_sections(out: Path, sections: list[Section]) -> list[str]:
    names: list[str] = []
    for number, section in enumerate(sections, start=1):
        name = f"{number:02d}-{_slugify(section.title)}.md"
        (out / name).write_text(f"# {section.title}\n\n{section.body}\n", encoding="utf-8")
        names.append(name)
    return names


def _write_index(
    out: Path, title: str, source_name: str, sections: list[Section], files: list[str]
) -> None:
    total_words = sum(s.word_count for s in sections)
    counts = [count_tokens(s.body) for s in sections]
    lines = [
        f"# {title}",
        "",
        f"Fonte: `{source_name}`  ",
        f"Seções: {len(sections)} · Palavras: {total_words} · "
        f"Tokens: {sum(counts)} ({tokenizer_name()})",
        "",
        "## Sumário",
        "",
    ]
    for section, name, tokens in zip(sections, files, counts):
        lines.append(
            f"- [{section.title}]({name}) · {section.word_count} palavras · {tokens} tokens"
        )
    (out / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_llms_txt(
    out: Path, title: str, sections: list[Section], files: list[str]
) -> None:
    summary = sections[0].body[:200].replace("\n", " ").strip() if sections else ""
    lines = [f"# {title}", "", f"> {summary}", "", "## Seções", ""]
    for section, name in zip(sections, files):
        lines.append(f"- [{section.title}]({name})")
    (out / "llms.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
