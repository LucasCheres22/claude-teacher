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
| Tokens do pacote | Tokens de `INDEX.md`, todas as seções e `llms.txt`: o que um leitor carrega no pior caso. |
| Razão do pacote | Tokens do pacote divididos pelos tokens da fonte. Acima de 100% significa que o pacote é maior que o texto original: o índice e o `llms.txt` repetem títulos. Isso não é compressão. |
| Tokens do CORE | Tokens do `CORE.md` gerado com `--condense 0.3` (provedor extrativo). Seleciona cerca de 30% das frases, mas cada item leva o marcador `(p. N)` e o texto da frase pode ser mais longo que a média. |
| Razão do CORE | Tokens do CORE divididos pelos tokens da fonte. É a medida de compressão real. |
| Retenção de termos-chave | Dos 50 termos mais frequentes da fonte (sem palavras funcionais), a fração que aparece no CORE. Proxy de cobertura de conteúdo, não de sentido. |
| Retenção da linha de base | Mesma medida, mas usando só os 30% iniciais do texto. É o piso: um método só vale se superar essa linha. |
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

## Resultado atual da condensação extrativa

Seleção: TF-IDF entre seções, bônus para a frase de abertura e cobertura gulosa
de termos (sem redundância). Medido com `--condense 0.3` nos três documentos do corpus.

Retenção geral (50 termos mais frequentes, sem palavras funcionais):

| Arquivo | Tokens do CORE | Razão do CORE | Retenção CORE | Linha de base (30% iniciais) |
| --- | --- | --- | --- | --- |
| apostila-exemplo.pdf | 130 | 53% | 41% | 49% |
| horta-urbana.md | 1090 | 40% | 78% | 86% |
| navegacao-maritima.md | 1098 | 44% | 82% | 78% |

Retenção tardia (termos cuja primeira aparição fica depois dos 30% iniciais):

| Arquivo | Termos tardios | CORE | 30% iniciais do texto | 30% iniciais de cada seção |
| --- | --- | --- | --- | --- |
| apostila-exemplo.pdf | 22 | 36% | 14% | 23% |
| horta-urbana.md | 50 | 70% | 0% | 48% |
| navegacao-maritima.md | 50 | 56% | 0% | 38% |

Leitura honesta:

- A retenção geral **não discrimina**: quase todos os termos-chave já aparecem
  no começo do texto, então a linha de base global vai bem ou mal conforme o
  documento. Por isso ela não é usada para decidir entre métodos.
- A retenção tardia é a medida que importa. O CORE supera a linha de base justa
  (30% iniciais de cada seção) nos três documentos.
- Ainda assim, o CORE fica longe do que é necessário: cobre só 36% a 70% dos
  termos tardios. Medir cobertura de termos não diz se o sentido foi preservado.
- A razão do CORE passa de 30%, porque cada item leva `(p. N)` e frases longas
  custam mais tokens.
- Amostras pequenas: três documentos do corpus. Em artigos reais, fora do corpus
  do repositório, a retenção tardia do método chegou a 100% em dois PDFs de arXiv
  (CC BY 4.0), mas esses PDFs não estão versionados, e a medida satura nesses textos.
