# Contribuindo com o claude-teacher

1. Crie um ambiente virtual e instale o projeto com as dependências de teste:

   ```bash
   python -m venv .venv
   .venv/bin/pip install -e ".[dev]"        # Windows: .venv\Scripts\pip install -e ".[dev]"
   ```

2. Rode os testes antes de abrir um pull request:

   ```bash
   python -m pytest -q
   ```

3. Ao corrigir um problema, inclua um teste que falharia sem a correção.

4. PDFs usados em testes devem ser gerados por código (veja `examples/make_sample_pdf.py`) ou ter licença aberta compatível com MIT. Cite a fonte e a licença no próprio pull request.

Mudanças grandes (nova fase, nova dependência) devem ser discutidas em uma issue antes. Dependências precisam ser compatíveis com MIT e não podem puxar PyTorch sem discussão.
