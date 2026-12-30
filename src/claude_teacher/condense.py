"""Condensação: reduz cada seção a suas frases principais, com referência à página.

Dois provedores:
- `extractive` (padrão, sem rede): pontua frases pela frequência de termos do
  documento e mantém as melhores, na ordem original. Nada é reescrito.
- `claude` (opcional): pede a um modelo da Anthropic um resumo por seção, com
  as páginas citadas. Precisa do pacote `anthropic` e de ANTHROPIC_API_KEY, e
  consome tokens da API.

A página de cada frase vem das âncoras `<!-- p:N -->` que `pdf_layout` escreve.
Sem âncora, assume a página 1, que é o padrão do conversor.
"""

from __future__ import annotations

import math
import os
import re
from collections import Counter
from dataclasses import dataclass
from typing import Protocol

from claude_teacher.segment import PAGE_MARK, Section

DEFAULT_MODEL = "claude-haiku-5-5"
MIN_SENTENCE_WORDS = 4

_STOPWORDS = {
    # português
    "a", "o", "as", "os", "um", "uma", "uns", "umas", "de", "do", "da", "dos", "das",
    "em", "no", "na", "nos", "nas", "por", "para", "com", "sem", "que", "e", "ou",
    "se", "é", "são", "foi", "ser", "ter", "tem", "como", "mais", "menos", "também",
    "quando", "onde", "isso", "este", "esta", "esse", "essa", "ao", "aos", "pelo",
    "pela", "seu", "sua", "seus", "suas", "não", "sim",
    # inglês
    "the", "and", "for", "are", "with", "that", "this", "from", "not", "but", "was",
    "were", "has", "have", "its", "into", "than", "then", "can", "will", "our",
}
_WORD = re.compile(r"[^\W\d_]{3,}", re.UNICODE)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9(\[])")


@dataclass(frozen=True)
class Sentence:
    text: str
    page: int


class Provider(Protocol):
    name: str

    def condense(self, title: str, text: str, keep: int) -> list[str]:
        """Devolve até `keep` frases-chave de `text`, cada uma com a página entre parênteses."""
        ...


def condense_sections(
    sections: list[Section],
    ratio: float,
    provider: Provider | None = None,
) -> str:
    """Gera o CORE.md: para cada seção, a fração `ratio` das frases principais.

    Cada item traz a página de origem, por exemplo "(p. 3)". Seções sem
    frases suficientes para condensar são listadas inteiras, sem reescrita.
    """
    if not 0 < ratio <= 1:
        raise ValueError("ratio deve estar entre 0 (exclusivo) e 1")
    provider = provider or ExtractiveProvider(sections)

    lines = [
        "# Núcleo condensado",
        "",
        f"Provedor: `{provider.name}` · Proporção mantida: {ratio:.0%}. "
        "Cada item indica a página de origem.",
        "",
    ]
    for section, pages in _with_pages(sections):
        sentences = _sentences(section.body, pages)
        if not sentences:
            continue
        keep = max(1, round(len(sentences) * ratio))
        lines.append(f"## {section.title}")
        lines.append("")
        for text in provider.condense(section.title, _join(sentences), keep):
            lines.append(f"- {text}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _with_pages(sections: list[Section]) -> list[tuple[Section, int]]:
    """Página inicial de cada seção, carregada das âncoras da seção anterior."""
    current = 1
    result: list[tuple[Section, int]] = []
    for section in sections:
        result.append((section, current))
        marks = PAGE_MARK.findall(section.body)
        if marks:
            current = int(marks[-1])
    return result


def _sentences(body: str, start_page: int) -> list[Sentence]:
    """Frases do corpo com a página em que aparecem. Ignora código, tabelas e títulos."""
    page = start_page
    sentences: list[Sentence] = []
    for block in re.split(r"\n\s*\n", body):
        marks = PAGE_MARK.findall(block)
        prose = PAGE_MARK.sub(" ", block).strip()
        if marks:
            # a âncora vale para o texto que vem depois dela dentro do bloco
            page = int(marks[0])
        if not prose or _is_markup(prose):
            continue
        for sentence in _SENTENCE_END.split(" ".join(prose.split())):
            if len(_WORD.findall(sentence)) >= MIN_SENTENCE_WORDS:
                sentences.append(Sentence(text=sentence.strip(), page=page))
        if marks:
            page = int(marks[-1])
    return sentences


def _is_markup(block: str) -> bool:
    first = block.lstrip()[:1]
    return first in {"#", "|", "`", "~"} or block.lstrip().startswith(("- ", "* ", "> "))


def _join(sentences: list[Sentence]) -> str:
    return "\n".join(f"{s.text} (p. {s.page})" for s in sentences)


class ExtractiveProvider:
    """Escolhe as frases mais representativas, sem rede.

    Critérios:
    - TF-IDF entre seções: um termo vale mais quando é frequente na seção e raro
      no documento. Assim, termos que aparecem em todo capítulo pesam menos.
    - Frase de abertura da seção recebe um bônus, porque costuma definir o tema.
    - Frases muito curtas ou muito longas são penalizadas.
    - Cobertura gulosa: a cada passo escolhe a frase que mais acrescenta termos
      ainda não cobertos. Isso evita frases redundantes sem regra fixa de similaridade.
    """

    name = "extractive"
    OPENING_BONUS = 1.3

    def __init__(self, sections: list[Section]) -> None:
        self._doc_freq: Counter[str] = Counter()
        for section in sections:
            self._doc_freq.update(set(_content_words(PAGE_MARK.sub(" ", section.body))))
        self._n_sections = max(len(sections), 1)

    def _idf(self, word: str) -> float:
        return math.log((1 + self._n_sections) / (1 + self._doc_freq.get(word, 0))) + 1.0

    def condense(self, title: str, text: str, keep: int) -> list[str]:
        candidates = [line for line in text.split("\n") if line.strip()]
        local = Counter(_content_words(PAGE_MARK.sub(" ", text)))
        scored: list[tuple[float, int, str, set[str]]] = []
        for position, line in enumerate(candidates):
            words = set(_content_words(line))
            if not words:
                continue
            tf_idf = sum(local[w] * self._idf(w) for w in words)
            score = tf_idf / math.sqrt(len(words))
            if position == 0:
                score *= self.OPENING_BONUS
            n_words = len(_WORD_ANY.findall(line))
            if n_words > 40:
                score *= 0.7
            scored.append((score, position, line, words))

        # cobertura gulosa: a cada passo, escolhe a frase que mais acrescenta termos
        # informativos ainda não cobertos (o peso já desconta palavras comuns)
        chosen: list[tuple[int, str]] = []
        covered: set[str] = set()
        pool = [(position, line, words, score) for score, position, line, words in scored]
        while pool and len(chosen) < keep:
            best_index = max(
                range(len(pool)),
                key=lambda i: (
                    sum(self._idf(w) for w in pool[i][2] - covered) * pool[i][3]
                    / max(sum(self._idf(w) for w in pool[i][2]), 1e-9),
                    -pool[i][0],
                ),
            )
            position, line, words, _ = pool.pop(best_index)
            chosen.append((position, line))
            covered |= words
        # mantém a ordem original do texto
        return [line for _, line in sorted(chosen, key=lambda item: item[0])]


_WORD_ANY = re.compile(r"\S+")


def _content_words(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in _STOPWORDS]



class ClaudeProvider:
    """Resumo com um modelo da Anthropic. Requer o pacote `anthropic` e ANTHROPIC_API_KEY."""

    name = "claude"

    def __init__(self, model: str = DEFAULT_MODEL, client: object | None = None) -> None:
        self.model = model
        if client is None:
            if not os.environ.get("ANTHROPIC_API_KEY"):
                raise RuntimeError(
                    "Defina a variável ANTHROPIC_API_KEY para usar o provedor claude "
                    "(o uso é cobrado pela API)."
                )
            try:
                import anthropic
            except ImportError as exc:
                raise RuntimeError(
                    "Instale o provedor: pip install 'claude-teacher[llm]'"
                ) from exc
            client = anthropic.Anthropic()
        self._client = client

    def condense(self, title: str, text: str, keep: int) -> list[str]:
        prompt = (
            f"Seção: {title}\n\n"
            f"Texto (cada linha termina com a página de origem entre parênteses):\n{text}\n\n"
            f"Escreva até {keep} frases que preservem os fatos e termos técnicos do texto. "
            "Mantenha a página de origem no fim de cada frase, no formato (p. N). "
            "Não acrescente informações que não estejam no texto. "
            "Responda só com as frases, uma por linha, sem marcadores."
        )
        response = self._client.messages.create(  # type: ignore[attr-defined]
            model=self.model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        answer = "".join(block.text for block in response.content if hasattr(block, "text"))
        return [line.strip() for line in answer.splitlines() if line.strip()][:keep]
