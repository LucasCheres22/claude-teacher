from claude_teacher import ocr
from claude_teacher.cli import main


def test_csv_source_writes_patterns_md(tmp_path, capsys):
    source = tmp_path / "pessoas.csv"
    source.write_text("nome;idade\nAna;31\nBruno;\nCarla;45\n", encoding="utf-8")
    out = tmp_path / "perfil"
    assert main(["pack", str(source), "-o", str(out)]) == 0
    patterns = (out / "PATTERNS.md").read_text(encoding="utf-8")
    assert patterns.startswith("# PATTERNS")
    assert "idade" in patterns


def test_verify_command_reports_ok_for_fresh_pack(tmp_path, capsys):
    source = tmp_path / "doc.md"
    source.write_text("# Doc\n\n## Cap\n\nUma frase com algumas palavras suficientes aqui.\n", encoding="utf-8")
    out = tmp_path / "saida"
    assert main(["pack", str(source), "-o", str(out)]) == 0
    assert main(["verify", str(source), str(out)]) == 0
    assert "OK:" in capsys.readouterr().out


def test_scanned_pdf_with_ocr_flag_without_engine_fails_cleanly(tmp_path, monkeypatch, capsys):
    from reportlab.pdfgen import canvas

    pdf = tmp_path / "escaneado.pdf"
    c = canvas.Canvas(str(pdf))
    c.rect(72, 72, 200, 200, fill=1)
    c.showPage()
    c.save()
    monkeypatch.setattr(ocr.shutil, "which", lambda name: None)
    assert main(["pack", str(pdf), "-o", str(tmp_path / "out"), "--ocr"]) == 1
    assert "OCRmyPDF" in capsys.readouterr().err
