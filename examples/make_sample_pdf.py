"""Gera um PDF de exemplo sintético para testar a conversão.

O documento não é de terceiros: é criado aqui com reportlab, para que possa
ser versionado sem problemas de direitos autorais.

Uso:
    python examples/make_sample_pdf.py
"""

from __future__ import annotations

from pathlib import Path

from reportlab.pdfgen import canvas

OUT = Path(__file__).with_name("apostila-exemplo.pdf")
HEADER = "Curso de Estatística Básica"


def _header_footer(c: canvas.Canvas, page: int) -> None:
    c.setFont("Helvetica", 9)
    c.drawString(72, 810, HEADER)
    c.drawString(300, 40, f"Página {page}")


def _lines(c: canvas.Canvas, y: float, items: list[str], size: int = 11) -> float:
    c.setFont("Helvetica", size)
    for text in items:
        c.drawString(72, y, text)
        y -= 16
    return y


def _bold(c: canvas.Canvas, y: float, text: str, size: int = 14) -> float:
    c.setFont("Helvetica-Bold", size)
    c.drawString(72, y, text)
    return y - 22


def build(path: Path = OUT) -> Path:
    c = canvas.Canvas(str(path))

    # Página 1: título do documento, capítulo 1 e subtítulo em negrito, do mesmo tamanho do corpo
    _header_footer(c, 1)
    c.setFont("Helvetica-Bold", 22)
    c.drawString(72, 740, "Medidas de Tendência Central")
    y = _bold(c, 700, "1. Média aritmética")
    y = _lines(c, y, [
        "A média aritmética é a soma dos valores dividida pela quantidade de valores.",
        "Ela é sensível a valores extremos, por isso deve ser lida com cuidado.",
    ])
    y = _bold(c, y - 10, "1.1 Média ponderada", size=11)
    _lines(c, y, [
        "Na média ponderada, cada valor recebe um peso antes da soma.",
        "Use-a quando alguns dados têm mais importância que outros.",
    ])
    c.showPage()

    # Página 2: tabela de notas e capítulo 2
    _header_footer(c, 2)
    y = _bold(c, 760, "2. Tabela de notas", size=14)
    rows = [
        ("Aluno", "Prova 1", "Prova 2"),
        ("Ana", "7,5", "8,0"),
        ("Bruno", "6,0", "7,0"),
        ("Carla", "9,0", "8,5"),
    ]
    xs = [72, 220, 340]
    for r, row in enumerate(rows):
        c.setFont("Helvetica-Bold" if r == 0 else "Helvetica", 11)
        for x, cell in zip(xs, row):
            c.drawString(x, y, cell)
        y -= 18
    y = _bold(c, y - 14, "3. Mediana")
    _lines(c, y, [
        "A mediana é o valor central de um conjunto ordenado de dados.",
        "Diferente da média, ela não muda muito com valores extremos.",
    ])
    c.showPage()

    # Página 3: capítulo 4 e fechamento
    _header_footer(c, 3)
    y = _bold(c, 760, "4. Moda")
    _lines(c, y, [
        "A moda é o valor que aparece com mais frequência no conjunto.",
        "Um conjunto pode não ter moda, ou ter mais de uma.",
    ])
    c.showPage()

    c.save()
    return path


if __name__ == "__main__":
    print(build())
