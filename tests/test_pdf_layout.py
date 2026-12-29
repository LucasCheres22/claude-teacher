from pathlib import Path

import pytest

from claude_teacher.pdf_layout import pdf_to_markdown

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "apostila-exemplo.pdf"


@pytest.fixture(scope="module")
def example_md() -> str:
    return pdf_to_markdown(EXAMPLE)


def test_document_title_is_h1(example_md):
    assert example_md.startswith("# Medidas de Tendência Central")


def test_chapters_are_h2_and_bold_subsection_is_h3(example_md):
    assert "## 1. Média aritmética" in example_md
    assert "### 1.1 Média ponderada" in example_md


def test_running_header_and_page_numbers_are_removed(example_md):
    assert "Curso de Estatística Básica" not in example_md
    assert "Página" not in example_md


def test_table_becomes_markdown_table(example_md):
    assert "| Aluno | Prova 1 | Prova 2 |" in example_md
    assert "| Ana | 7,5 | 8,0 |" in example_md
    assert "| --- | --- | --- |" in example_md


def test_body_paragraphs_are_kept(example_md):
    assert "A mediana é o valor central" in example_md
    assert "A moda é o valor que aparece" in example_md


def test_pdf_without_text_raises_clear_error(tmp_path):
    from reportlab.pdfgen import canvas

    pdf = tmp_path / "vazio.pdf"
    c = canvas.Canvas(str(pdf))
    c.rect(72, 72, 200, 200, fill=1)  # página sem texto, como um escaneado
    c.showPage()
    c.save()
    with pytest.raises(ValueError, match="não tem texto extraível"):
        pdf_to_markdown(pdf)


def test_bordered_table_is_read_by_pdfplumber(tmp_path):
    from reportlab.pdfgen import canvas

    pdf = tmp_path / "grade.pdf"
    c = canvas.Canvas(str(pdf))
    xs = [72, 200, 330, 460]
    tops = [712, 684, 656, 628]
    for top in tops:
        c.line(xs[0], top, xs[-1], top)
    for x in xs:
        c.line(x, tops[0], x, tops[-1])
    c.setFont("Helvetica", 11)
    rows = [("Aluno", "Prova 1", "Prova 2"), ("Ana", "7,5", "8,0"), ("Bruno", "6,0", "7,0")]
    for r, row in enumerate(rows):
        baseline = tops[r] - 16
        for x, cell in zip([80, 208, 338], row):
            c.drawString(x, baseline, cell)
    c.showPage()
    c.save()

    md = pdf_to_markdown(pdf)
    assert "| Aluno | Prova 1 | Prova 2 |" in md
    assert "| Bruno | 6,0 | 7,0 |" in md
