from claude_teacher.pack import pack


def test_pack_markdown_creates_index_sections_and_llms_txt(tmp_path):
    source = tmp_path / "livro.md"
    source.write_text(
        "# Guia de Álgebra\n\nIntrodução ao tema.\n\n## Grupos\n\nDefinição de grupo.\n\n"
        "## Anéis\n\nDefinição de anel.\n",
        encoding="utf-8",
    )
    out = pack(source, tmp_path / "saida")

    index = (out / "INDEX.md").read_text(encoding="utf-8")
    assert "# Guia de Álgebra" in index
    assert "[Grupos](02-grupos.md)" in index

    assert (out / "01-introducao.md").exists()
    assert "Definição de anel." in (out / "03-aneis.md").read_text(encoding="utf-8")

    llms = (out / "llms.txt").read_text(encoding="utf-8")
    assert llms.startswith("# Guia de Álgebra")
    assert "## Seções" in llms


def test_slug_handles_accents(tmp_path):
    source = tmp_path / "x.txt"
    source.write_text("## Introdução à Teoria\n\nTexto.\n", encoding="utf-8")
    out = pack(source, tmp_path / "saida", title="Doc")
    assert (out / "01-introducao-a-teoria.md").exists()
