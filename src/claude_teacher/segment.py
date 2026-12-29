"""Divisão do Markdown em seções para que cada arquivo caiba e faça sentido sozinho."""

from __future__ import annotations

import re
from dataclasses import dataclass

PAGE_MARK = re.compile(r"<!--\s*p:(\d+)\s*-->")
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.*\S)[ \t]*$", re.MULTILINE)
_FENCE = re.compile(r"^(```|~~~).*?^\1[ \t]*$", re.MULTILINE | re.DOTALL)


@dataclass(frozen=True)
class Section:
    title: str
    body: str

    @property
    def word_count(self) -> int:
        return len(PAGE_MARK.sub(" ", self.body).split())


def segment(
    text: str, max_level: int = 2, max_chars: int = 6000, min_words: int = 0
) -> list[Section]:
    """Divide o texto nos títulos de nível até `max_level`.

    Títulos dentro de blocos de código são ignorados. Subtítulos mais profundos
    ficam dentro do corpo da seção, preservando a hierarquia. Seções maiores que
    `max_chars` são quebradas, primeiro em parágrafos e, se preciso, em linhas.
    Seções com menos de `min_words` palavras são juntadas à anterior, como subtítulo
    `####`, para não gerar um arquivo por rótulo curto. Desligado por padrão (0).
    """
    fenced = [(m.start(), m.end()) for m in _FENCE.finditer(text)]
    headings = [
        m
        for m in _HEADING.finditer(text)
        if len(m.group(1)) <= max_level and not _inside(m.start(), fenced)
    ]

    if not headings:
        return _split_long(text, "Conteúdo", max_chars)

    return _merge_small(_collect(text, headings, max_chars), min_words)


def _collect(text: str, headings: list[re.Match[str]], max_chars: int) -> list[Section]:
    sections: list[Section] = []
    preamble = text[: headings[0].start()].strip()
    if preamble:
        sections.extend(_split_long(preamble, "Introdução", max_chars))

    for index, match in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        body = text[match.end() : end].strip()
        sections.extend(_split_long(body, match.group(2).strip(), max_chars))

    return sections


def _merge_small(sections: list[Section], min_words: int) -> list[Section]:
    merged: list[Section] = []
    for section in sections:
        if merged and section.word_count < min_words:
            previous = merged[-1]
            body = f"{previous.body}\n\n#### {section.title}\n\n{section.body}".strip()
            merged[-1] = Section(title=previous.title, body=body)
        else:
            merged.append(section)
    return merged


def _inside(position: int, spans: list[tuple[int, int]]) -> bool:
    return any(start <= position < end for start, end in spans)


def _pieces(body: str, max_chars: int) -> list[str]:
    """Quebra o corpo em pedaços de no máximo `max_chars`, sem cortar palavras."""
    pieces: list[str] = []
    for paragraph in body.split("\n\n"):
        if len(paragraph) <= max_chars:
            pieces.append(paragraph)
            continue
        for line in paragraph.split("\n"):
            while len(line) > max_chars:
                cut = line.rfind(" ", 0, max_chars)
                cut = cut if cut > 0 else max_chars
                pieces.append(line[:cut].strip())
                line = line[cut:].strip()
            pieces.append(line)
    return [p for p in pieces if p]


def _split_long(body: str, title: str, max_chars: int) -> list[Section]:
    if len(body) <= max_chars:
        return [Section(title=title, body=body)]

    parts: list[str] = []
    current = ""
    for piece in _pieces(body, max_chars):
        if current and len(current) + len(piece) + 2 > max_chars:
            parts.append(current.strip())
            current = ""
        current = f"{current}\n\n{piece}" if current else piece
    if current.strip():
        parts.append(current.strip())

    return [
        Section(title=f"{title} (parte {i})", body=part)
        for i, part in enumerate(parts, start=1)
    ]
