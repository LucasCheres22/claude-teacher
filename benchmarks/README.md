# Benchmarks

Harness de avaliação do pacote gerado por `claude_teacher.pack`. Mede tamanho,
seções e custo em tokens de cada fonte do corpus. **Não mede qualidade das
respostas** (veja "O que ainda não é medido").

## Como rodar

Na raiz do repositório, com o ambiente virtual já criado (não instala nada):

Bash (Linux/macOS):

```bash
PYTHONPATH=src .venv/bin/python benchmarks/run_benchmarks.py
```

Windows (PowerShell ou cmd):

```bat
set PYTHONPATH=src
.venv\Scripts\python.exe benchmarks\run_benchmarks.py
```

O script imprime uma tabela Markdown, grava a mesma tabela em
`benchmarks/results/latest.md` e sai com código 0. Cada fonte é convertida
em uma pasta temporária dentro de `benchmarks/results/`, que é apagada ao fim
de cada medição. A pasta `benchmarks/results/` está no `.gitignore` de
`benchmarks/`.

Se uma fonte falhar, a linha da tabela mostra `ERRO:` com a mensagem e as
demais fontes continuam sendo medidas.

## Corpus

`benchmarks/corpus/manifest.json` lista as fontes: arquivo, licença, origem e
título. Entradas atuais:

- `examples/apostila-exemplo.pdf` (referenciado, não copiado; MIT, gerado por
  `examples/make_sample_pdf.py`);
- dois textos em Markdown escritos para o benchmark (CC0), em português, com
  títulos, listas e tabela.

Para incluir outra fonte, adicione uma entrada ao manifest. O campo `file` é
relativo à pasta `benchmarks/corpus/`.

## Métricas

| Coluna | Significado |
| --- | --- |
| Palavras (fonte) | Palavras do texto da fonte após `to_markdown` e `normalize`. |
| Tokens (fonte) | Tokens do mesmo texto, pelo tokenizer `count_tokens`. |
| Seções | Quantidade de arquivos `NN-*.md` gerados. |
| Seções < 30 palavras | Seções com menos de 30 palavras no corpo, sem contar o título. Indica fragmentação excessiva. |
| Tokens do índice | Tokens do `INDEX.md`, o arquivo que um modelo lê primeiro para se orientar. |
| Razão de compressão | Tokens do índice divididos pelos tokens da fonte. Quanto menor, menos o índice custa em relação ao documento. |
| Tempo (s) | Tempo de `pack()` (conversão, segmentação e escrita), sem a contagem de tokens da fonte. |
| Títulos encontrados | Linhas de cabeçalho Markdown (`#` a `######`) na fonte normalizada. |

O tokenizer é indicado no topo da tabela. Se `tiktoken` não puder ser
carregado, a contagem cai para uma estimativa por palavras (`palavras × 1,3`)
e a tabela mostra esse nome. Os números só são comparáveis entre execuções com
o mesmo tokenizer.

Limitações de leitura:

- a razão de compressão mede só o índice. Não considera as seções, que um
  modelo pode precisar ler inteiras;
- o tokenizer `cl100k_base` não é o do Claude, então os valores absolutos são
  aproximados;
- o tempo depende da máquina e da primeira carga do tokenizer. Compare só
  execuções feitas no mesmo ambiente.

## O que ainda não é medido

- **Qualidade das respostas.** Não há modelo leitor nem perguntas de referência,
  então o harness não diz se um modelo responde melhor com o pacote do que com
  o texto original.
- **Perda de contexto.** Não mede se informações importantes ficaram fora do
  índice, de uma seção ou de uma junção entre seções.
- **Fidelidade.** Não compara o conteúdo gerado com a fonte além de contagens.

Esses itens dependem de um modelo leitor e de um conjunto de perguntas com
respostas conhecidas. Fazem parte da Fase 5 do projeto.
