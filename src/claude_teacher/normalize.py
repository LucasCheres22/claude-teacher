"""Limpeza leve do Markdown: quebras de linha de PDF e espaços excessivos.

Não remove linhas com base em repetição nem em aparência: uma linha só com
números ou uma palavra repetida pode ser dado. Cabeçalhos, rodapés e números
de página são tratados em `pdf_layout`, onde a posição na página é conhecida.
"""

from __future__ import annotations

import re

# Hífen no fim da linha. Se o fragmento seguinte é uma palavra minúscula de
# pelo menos 3 letras, o hífen foi quebra de palavra e é removido ("conheci-\nmento").
# Caso contrário é um hífen de composto e fica ("Kolmogorov-\nArnold", "Student-\nt").
_HYPHEN_BREAK = re.compile(r"([A-Za-zà-ÿ]+)-\n([A-Za-zà-ÿ]+)")


def _join_hyphen(match: re.Match[str]) -> str:
    first, second = match.group(1), match.group(2)
    if len(first) >= 3 and second.islower() and len(second) >= 3:
        return first + second
    return f"{first}-{second}"


def normalize(text: str) -> str:
    """Devolve o texto com quebras de linha unificadas e linhas em branco contidas."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _HYPHEN_BREAK.sub(_join_hyphen, text)
    lines = [line.rstrip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"
