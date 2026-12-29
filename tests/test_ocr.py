import shutil
import subprocess
from pathlib import Path

import pytest

from claude_teacher import ocr

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PDF = ROOT / "examples" / "apostila-exemplo.pdf"


class _FakeResult:
    def __init__(self, returncode=0, stderr=""):
        self.returncode = returncode
        self.stdout = ""
        self.stderr = stderr


def test_find_ocr_engine_returns_name_when_on_path(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/" + name)
    assert ocr.find_ocr_engine() == "ocrmypdf"


def test_find_ocr_engine_none_when_missing(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert ocr.find_ocr_engine() is None


def test_tesseract_available(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert ocr.tesseract_available() is False
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/tesseract")
    assert ocr.tesseract_available() is True


def test_ocr_pdf_builds_argument_list(monkeypatch, tmp_path):
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/" + name)
    source = tmp_path / "scan.pdf"
    source.write_bytes(b"%PDF-fake")
    output = tmp_path / "out.pdf"
    calls = {}

    def fake_run(args, **kwargs):
        calls["args"] = args
        calls["kwargs"] = kwargs
        return _FakeResult(0)

    monkeypatch.setattr(subprocess, "run", fake_run)
    result = ocr.ocr_pdf(source, output)

    assert result == output
    assert calls["args"] == [
        "ocrmypdf",
        "--language",
        "por+eng",
        "--skip-text",
        "--output-type",
        "pdf",
        str(source),
        str(output),
    ]
    assert isinstance(calls["args"], list)
    assert not calls["kwargs"].get("shell", False)
    assert calls["kwargs"]["timeout"] == 3600
    assert calls["kwargs"]["capture_output"] is True


def test_ocr_pdf_error_includes_stderr_tail(monkeypatch, tmp_path):
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/" + name)
    stderr = "\n".join(f"linha {i}" for i in range(30))
    monkeypatch.setattr(subprocess, "run", lambda args, **kw: _FakeResult(2, stderr))

    with pytest.raises(RuntimeError) as info:
        ocr.ocr_pdf(tmp_path / "a.pdf", tmp_path / "b.pdf")

    message = str(info.value)
    assert "linha 29" in message
    assert "linha 10" in message
    assert "linha 9" not in message


def test_missing_engine_raises_with_install_hint(monkeypatch, tmp_path):
    monkeypatch.setattr(shutil, "which", lambda name: None)

    def fail_run(*args, **kwargs):
        raise AssertionError("subprocess must not run without the engine")

    monkeypatch.setattr(subprocess, "run", fail_run)
    with pytest.raises(RuntimeError, match="ocrmypdf"):
        ocr.ocr_pdf(tmp_path / "a.pdf", tmp_path / "b.pdf")


def test_output_equal_to_source_is_refused(monkeypatch, tmp_path):
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/" + name)

    def fail_run(*args, **kwargs):
        raise AssertionError("subprocess must not run when output == source")

    monkeypatch.setattr(subprocess, "run", fail_run)
    source = tmp_path / "scan.pdf"
    source.write_bytes(b"%PDF-fake")
    with pytest.raises(RuntimeError):
        ocr.ocr_pdf(source, source)


def test_needs_ocr_true_for_blank_pdf(tmp_path):
    reportlab_canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    pdf = tmp_path / "blank.pdf"
    c = reportlab_canvas.Canvas(str(pdf))
    c.showPage()
    c.save()
    assert ocr.needs_ocr(pdf) is True


def test_needs_ocr_false_for_text_pdf():
    assert SAMPLE_PDF.exists(), f"exemplo ausente: {SAMPLE_PDF}"
    assert ocr.needs_ocr(SAMPLE_PDF) is False


@pytest.mark.skipif(
    ocr.find_ocr_engine() is None or not ocr.tesseract_available(),
    reason="requer ocrmypdf e tesseract instalados",
)
def test_integration_ocr_on_blank_pdf(tmp_path):
    reportlab_canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    source = tmp_path / "blank.pdf"
    c = reportlab_canvas.Canvas(str(source))
    c.showPage()
    c.save()
    output = tmp_path / "out.pdf"
    assert ocr.ocr_pdf(source, output).exists()
