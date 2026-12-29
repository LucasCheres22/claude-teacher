"""Casos que antes falhavam ou perdiam conteúdo em silêncio."""

import pytest

from claude_teacher.ingest import to_markdown
from claude_teacher.pack import pack
from claude_teacher.pdf_layout import pdf_to_markdown
from claude_teacher.segment import segment

reportlab = pytest.importorskip("reportlab")
from reportlab.lib.pdfencrypt import StandardEncryption  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402


def test_bom_does_not_hide_the_title(tmp_path):
    source = tmp_path / "bom.md"
    source.write_bytes("\ufeff# Título Real\n\nCorpo do texto.\n".encode("utf-8"))
    out = pack(source, tmp_path / "saida")
    assert (out / "INDEX.md").read_text(encoding="utf-8").startswith("# Título Real")


def test_cp1252_text_file_is_read(tmp_path):
    source = tmp_path / "antigo.txt"
    source.write_bytes("Introdução à estatística: média e mediana são medidas.".encode("cp1252"))
    assert "estatística" in to_markdown(source)


def test_empty_source_is_rejected(tmp_path):
    source = tmp_path / "vazio.txt"
    source.write_text("   \n\n  ", encoding="utf-8")
    with pytest.raises(ValueError, match="não tem texto utilizável"):
        pack(source, tmp_path / "saida")


def test_rerun_removes_stale_sections(tmp_path):
    out = tmp_path / "saida"
    long_source = tmp_path / "longo.md"
    long_source.write_text("# T\n\n" + "\n\n".join(f"## S{i}\n\ntexto {i}" for i in range(4)), encoding="utf-8")
    pack(long_source, out)
    short_source = tmp_path / "curto.md"
    short_source.write_text("# T\n\n## S0\n\ntexto", encoding="utf-8")
    pack(short_source, out)
    section_files = sorted(p.name for p in out.glob("[0-9][0-9]-*.md"))
    assert section_files == ["01-s0.md"]


def test_headings_inside_code_fences_are_not_sections():
    text = "## Código\n\n```python\n# comentário, não é título\nx = 1\n```\n\n## Fim\n\nok\n"
    titles = [s.title for s in segment(text)]
    assert titles == ["Código", "Fim"]


def test_long_block_without_blank_lines_is_split():
    text = "\n".join(["linha de log " * 10] * 400)  # ~26 mil caracteres, sem linhas em branco
    sections = segment(text, max_chars=3000)
    assert len(sections) > 1
    assert all(len(s.body) <= 3000 for s in sections)


def test_numeric_and_repeated_data_lines_survive_markdown_input(tmp_path):
    source = tmp_path / "dados.txt"
    source.write_text("\n".join(["0", "7"] * 4 + ["Sim"] * 6), encoding="utf-8")
    content = to_markdown(source)
    assert content.split().count("Sim") == 6
    assert content.split().count("0") == 4


def test_repeated_question_lines_are_not_dropped_as_headers(tmp_path):
    from reportlab.pdfgen import canvas

    pdf = tmp_path / "exercicios.pdf"
    c = canvas.Canvas(str(pdf))
    for page in range(1, 5):
        c.setFont("Helvetica", 11)
        c.drawString(72, 700, "Questão 1: explique o conceito.")
        c.drawString(72, 680, f"Texto do item da página {page}, com conteúdo suficiente.")
        c.showPage()
    c.save()
    assert pdf_to_markdown(pdf).count("Questão 1: explique o conceito.") == 4


def test_encrypted_pdf_gives_clear_error(tmp_path):
    pdf = tmp_path / "protegido.pdf"
    c = canvas.Canvas(str(pdf), encrypt=StandardEncryption("senha-do-usuario", "dono"))
    c.drawString(72, 700, "Texto secreto.")
    c.showPage()
    c.save()
    with pytest.raises(ValueError, match="senha"):
        pdf_to_markdown(pdf)


def test_rotated_text_is_not_turned_into_headings(tmp_path):
    pdf = tmp_path / "rotacionado.pdf"
    c = canvas.Canvas(str(pdf))
    c.setFont("Helvetica", 11)
    c.drawString(72, 700, "Corpo do texto normal, na horizontal, com algumas palavras.")
    c.saveState()
    c.translate(20, 300)
    c.rotate(90)
    c.drawString(0, 0, "MARCA D'AGUA LATERAL")
    c.restoreState()
    c.showPage()
    c.save()
    md = pdf_to_markdown(pdf)
    assert "MARCA" not in md
    assert "Corpo do texto normal" in md


def test_tiny_sections_are_merged_into_previous_one():
    text = (
        "## Capítulo longo\n\n" + "palavra " * 50 + "\n\n"
        "## JPL\n\nVirou rótulo.\n\n"
        "## Capítulo seguinte\n\n" + "outra " * 50
    )
    sections = segment(text, min_words=30)
    assert [s.title for s in sections] == ["Capítulo longo", "Capítulo seguinte"]
    assert "#### JPL" in sections[0].body and "Virou rótulo." in sections[0].body
