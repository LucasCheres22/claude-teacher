from claude_teacher.normalize import normalize


def test_keeps_numeric_data_lines():
    text = "\n".join(["0", "7", "0", "7", "0", "7"])
    assert normalize(text).split() == ["0", "7", "0", "7", "0", "7"]


def test_keeps_repeated_short_lines():
    text = "\n".join(["Sim"] * 6)
    assert normalize(text).split() == ["Sim"] * 6


def test_joins_hyphenated_lowercase_fragments():
    assert "conhecimento" in normalize("conheci-\nmento acumulado")


def test_keeps_hyphen_before_single_letter_fragment():
    # "Student-t" é um termo técnico; não pode virar "Studentt"
    assert "Student-t" in normalize("the Student-\nt process")


def test_keeps_hyphen_before_capitalized_fragment():
    assert "Kolmogorov-" in normalize("Kolmogorov-\nArnold networks")


def test_collapses_blank_lines():
    assert "\n\n\n" not in normalize("a\n\n\n\n\nb")
