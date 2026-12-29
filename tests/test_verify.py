from claude_teacher.pack import pack
from claude_teacher.verify import check_pack, verify_folder

SOURCE = (
    "# Guia de Álgebra\n\n"
    "Introdução ao tema com uma frase inteira.\n\n"
    "## Grupos\n\n"
    "Um grupo é um conjunto com operação associativa.\n"
    "Segunda linha do grupo.\n\n"
    "## Anéis\n\n"
    "Um anel tem duas operações. Esta frase será removida.\n"
)


def _make_pack(tmp_path, text=SOURCE):
    source = tmp_path / "livro.md"
    source.write_text(text, encoding="utf-8")
    out = tmp_path / "saida"
    pack(source, out)
    return source, out


def test_fresh_pack_is_ok(tmp_path):
    source, out = _make_pack(tmp_path)
    report = check_pack(source, out)
    assert report.ok, report
    assert report.missing_lines == []
    assert report.problems == []
    assert report.sections_listed == report.sections_on_disk == 3
    assert report.index_word_total == report.sections_word_total > 0
    assert verify_folder(out).ok


def test_deleted_section_is_detected(tmp_path):
    source, out = _make_pack(tmp_path)
    (out / "02-grupos.md").unlink()
    report = check_pack(source, out)
    assert not report.ok
    assert any("02-grupos.md" in p and "não existe" in p for p in report.problems)
    assert any("Um grupo é um conjunto" in line for line in report.missing_lines)
    assert report.sections_on_disk == 2
    assert not verify_folder(out).ok


def test_stale_section_is_detected(tmp_path):
    source, out = _make_pack(tmp_path)
    (out / "04-stale.md").write_text("# Antiga\n\nTexto antigo.\n", encoding="utf-8")
    report = check_pack(source, out)
    assert not report.ok
    assert any("04-stale.md" in p and "órfão" in p for p in report.problems)
    assert verify_folder(out).problems
    assert not verify_folder(out).ok


def test_removed_sentence_is_reported_as_missing(tmp_path):
    source, out = _make_pack(tmp_path)
    target = out / "03-aneis.md"
    text = target.read_text(encoding="utf-8")
    target.write_text(text.replace(" Esta frase será removida.", ""), encoding="utf-8")
    report = check_pack(source, out)
    assert not report.ok
    assert any("Esta frase será removida." in line for line in report.missing_lines)
    assert any("Contagem de palavras diverge" in p for p in report.problems)


def test_llms_txt_mismatch_is_detected(tmp_path):
    source, out = _make_pack(tmp_path)
    llms = out / "llms.txt"
    llms.write_text(
        llms.read_text(encoding="utf-8").replace("- [Anéis](03-aneis.md)\n", ""),
        encoding="utf-8",
    )
    report = check_pack(source, out)
    assert not report.ok
    assert any("llms.txt e INDEX.md listam seções diferentes" in p for p in report.problems)


def test_line_dropped_by_normalize_is_not_missing(tmp_path):
    # normalize junta "conheci-" + "mento" e remove linhas em branco repetidas;
    # a verificação compara com o texto normalizado, então nada disso é perda.
    text = (
        "# Doc\n\n## Teoria\n\n"
        "O conheci-\nmento cresce.   \n\n\n\n"
        "Fim do texto.\n"
    )
    source, out = _make_pack(tmp_path, text)
    report = check_pack(source, out)
    assert report.ok, report
    assert report.missing_lines == []
