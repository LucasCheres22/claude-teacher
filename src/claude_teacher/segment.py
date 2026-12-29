"""Divisão do Markdown em seções para que cada arquivo caiba e faça sentido sozinho."""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING = re.compile(r"^(#{1,6})[ \t]+(.*\S)[ \t]*$", re.MULTILINE)


@dataclass(frozen=True)
class Section:
    title: str
    body: str

    @property
    def word_count(self) -> int:
        return len(self.body.split())


def segment(text: str, max_level: int = 2, max_chars: int = 6000) -> list[Section]:
    """Divide o texto nos títulos de nível até `max_level`.

    Subtítulos mais profundos ficam dentro do corpo da seção, preservando a hierarquia.
    Seções maiores que `max_chars` são quebradas em partes nas fronteiras de parágrafo.
    Sem títulos, o texto inteiro é dividido em partes de `max_chars`.
    """
    headings = [m for m in _HEADING.finditer(text) if len(m.group(1)) <= max_level]

    if not headings:
        return _split_long(text, "Conteúdo", max_chars)

    sections: list[Section] = []
    preamble = text[: headings[0].start()].strip()
    if preamble:
        sections.extend(_split_long(preamble, "Introdução", max_chars))

    for index, match in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        body = text[match.end() : end].strip()
        sections.extend(_split_long(body, match.group(2).strip(), max_chars))

    return sections


def _split_long(body: str, title: str, max_chars: int) -> list[Section]:
    if len(body) <= max_chars:
        return [Section(title=title, body=body)]

    parts: list[str] = []
    current = ""
    for paragraph in body.split("\n\n"):
        if current and len(current) + len(paragraph) + 2 > max_chars:
            parts.append(current.strip())
            current = ""
        current = f"{current}\n\n{paragraph}" if current else paragraph
    if current.strip():
        parts.append(current.strip())

    return [
        Section(title=f"{title} (parte {i})", body=part)
        for i, part in enumerate(parts, start=1)
    ]
