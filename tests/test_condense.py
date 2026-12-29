from types import SimpleNamespace

import pytest

from claude_teacher.condense import ClaudeProvider, condense_sections
from claude_teacher.pack import pack
from claude_teacher.segment import Section


def _section(title, body):
    return Section(title=title, body=body)


def test_ratio_must_be_between_zero_and_one():
    with pytest.raises(ValueError):
        condense_sections([_section("A", "Uma frase com palavras suficientes aqui.")], 0)
    with pytest.raises(ValueError):
        condense_sections([_section("A", "Uma frase com palavras suficientes aqui.")], 1.5)


def test_keeps_fraction_of_sentences_in_original_order():
    body = " ".join(
        f"Frase número {i} sobre estatística com termos suficientes." for i in range(10)
    )
    core = condense_sections([_section("Estatística", body)], 0.3)
    bullets = [line for line in core.splitlines() if line.startswith("- ")]
    assert len(bullets) == 3
    numbers = [int(b.split("número ")[1].split(" ")[0]) for b in bullets]
    assert numbers == sorted(numbers)


def test_page_anchors_set_the_page_of_each_sentence():
    body = (
        "Primeira frase desta página com termos suficientes.\n\n"
        "<!-- p:2 -->\n\n"
        "Segunda frase da página dois, também com termos suficientes."
    )
    core = condense_sections([_section("Cap", body)], 1.0)
    assert "Primeira frase desta página com termos suficientes. (p. 1)" in core
    assert "Segunda frase da página dois, também com termos suficientes. (p. 2)" in core


def test_code_tables_and_headings_are_not_condensed():
    body = (
        "```python\nx = 1  # comentário de código com palavras\n```\n\n"
        "| a | b |\n| --- | --- |\n\n"
        "Texto em prosa com palavras suficientes para contar como frase."
    )
    core = condense_sections([_section("Mix", body)], 1.0)
    assert "comentário de código" not in core
    assert "| a | b |" not in core
    assert "Texto em prosa com palavras suficientes" in core


class _FakeClient:
    def __init__(self, answer):
        self.answer = answer
        self.calls = []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(content=[SimpleNamespace(text=self.answer)])


def test_claude_provider_asks_for_page_references_and_parses_lines():
    client = _FakeClient("Frase um (p. 1)\nFrase dois (p. 2)\nFrase três (p. 2)")
    provider = ClaudeProvider(client=client)
    lines = provider.condense("Título", "texto (p. 1)", keep=2)
    assert lines == ["Frase um (p. 1)", "Frase dois (p. 2)"]
    prompt = client.calls[0]["messages"][0]["content"]
    assert "(p. N)" in prompt and "até 2 frases" in prompt


def test_claude_provider_without_key_explains_what_to_set(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        ClaudeProvider()


def test_pack_writes_core_md_only_when_asked(tmp_path):
    source = tmp_path / "x.md"
    source.write_text(
        "# Doc\n\n## Cap\n\nUma frase com termos suficientes para ser condensada aqui.\n",
        encoding="utf-8",
    )
    plain = pack(source, tmp_path / "sem")
    assert not (plain / "CORE.md").exists()
    condensed = pack(source, tmp_path / "com", condense_ratio=0.5)
    assert (condensed / "CORE.md").exists()
