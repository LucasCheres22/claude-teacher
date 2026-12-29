from claude_teacher.pack import pack
from claude_teacher.tokens import count_tokens, tokenizer_name


def test_count_tokens_is_positive_and_grows_with_text():
    short = count_tokens("média aritmética")
    long = count_tokens("média aritmética " * 50)
    assert 0 < short < long


def test_tokenizer_name_is_reported():
    assert tokenizer_name() in {"cl100k_base", "estimativa por palavras"}


def test_index_reports_tokens(tmp_path):
    source = tmp_path / "x.md"
    source.write_text("# Doc\n\n## Seção\n\nTexto com algumas palavras.\n", encoding="utf-8")
    out = pack(source, tmp_path / "saida")
    index = (out / "INDEX.md").read_text(encoding="utf-8")
    assert "Tokens:" in index and "tokens" in index
