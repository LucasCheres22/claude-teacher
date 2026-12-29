from claude_teacher.normalize import normalize


def test_removes_page_numbers():
    text = "Texto um.\n\n12\n\nTexto dois.\n\nPágina 3 / 40\n"
    result = normalize(text)
    assert "Texto um." in result and "Texto dois." in result
    assert "12" not in result.split()
    assert "40" not in result


def test_removes_repeated_running_header():
    header = "Manual de Estudo Avançado"
    text = "\n".join(f"{header}\n\nParágrafo {i}.\n" for i in range(6))
    result = normalize(text)
    assert header not in result
    assert "Parágrafo 0." in result and "Parágrafo 5." in result


def test_keeps_markdown_lines_even_if_repeated():
    text = "\n".join(["- item"] * 6)
    assert normalize(text).count("- item") == 6


def test_joins_hyphenated_line_breaks():
    assert "conhecimento" in normalize("conheci-\nmento acumulado")


def test_collapses_blank_lines():
    assert "\n\n\n" not in normalize("a\n\n\n\n\nb")
