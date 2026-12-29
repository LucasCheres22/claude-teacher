import pytest

from claude_teacher.pdf_layout import pdf_to_markdown

reportlab = pytest.importorskip("reportlab")
from reportlab.pdfgen import canvas  # noqa: E402


def _make_pdf(path):
    c = canvas.Canvas(str(path))
    c.setFont("Helvetica-Bold", 18)
    c.drawString(72, 760, "1. Medidas de tendência")
    c.setFont("Helvetica", 11)
    y = 730
    for i in range(20):
        c.drawString(72, y, f"Parágrafo {i} com texto suficiente para contar como corpo.")
        y -= 16
    c.showPage()
    c.save()


def test_detects_heading_by_font_size(tmp_path):
    pdf = tmp_path / "apostila.pdf"
    _make_pdf(pdf)
    md = pdf_to_markdown(pdf)
    assert "# 1. Medidas de tendência" in md
    assert "Parágrafo 3 com texto suficiente" in md


def test_empty_pdf_returns_empty_text(tmp_path):
    pdf = tmp_path / "vazio.pdf"
    c = canvas.Canvas(str(pdf))
    c.showPage()
    c.save()
    assert pdf_to_markdown(pdf).strip() == ""
