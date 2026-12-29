from claude_teacher.segment import segment


def test_splits_on_level_two_headings_and_keeps_subheadings():
    text = "Prefácio.\n\n## Capítulo 1\n\nTexto.\n\n### Detalhe\n\nMais.\n\n## Capítulo 2\n\nFim.\n"
    sections = segment(text)
    titles = [s.title for s in sections]
    assert titles == ["Introdução", "Capítulo 1", "Capítulo 2"]
    assert "### Detalhe" in sections[1].body


def test_without_headings_splits_by_size():
    paragraph = "palavra " * 100
    text = "\n\n".join([paragraph] * 10)
    sections = segment(text, max_chars=1500)
    assert len(sections) > 1
    assert all(len(s.body) <= 1500 for s in sections)
    assert sections[0].title.startswith("Conteúdo (parte 1)")


def test_long_section_is_split_into_parts():
    body = "\n\n".join(["x" * 400] * 10)
    text = f"## Longo\n\n{body}\n"
    sections = segment(text, max_chars=1000)
    assert [s.title for s in sections][0] == "Longo (parte 1)"
    assert len(sections) >= 4
