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


def test_empty_pdf_returns_empty_text(tmp_path):
    from reportlab.pdfgen import canvas

    pdf = tmp_path / "vazio.pdf"
    c = canvas.Canvas(str(pdf))
    c.showPage()
    c.save()
    assert pdf_to_markdown(pdf).strip() == ""
