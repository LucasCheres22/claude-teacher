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

Medido com `--condense 0.3` (30% das frases por seção) nos três documentos do corpus:

| Arquivo | Tokens do CORE | Razão do CORE | Retenção (CORE) | Retenção (linha de base) |
| --- | --- | --- | --- | --- |
| apostila-exemplo.pdf | 132 | 53% | 41% | 49% |
| horta-urbana.md | 1061 | 39% | 86% | 86% |
| navegacao-maritima.md | 1067 | 43% | 80% | 78% |

Leitura honesta:

- O CORE fica entre 39% e 53% da fonte, bem acima dos 30% pedidos, porque os itens
  levam marcadores de página e frases longas pesam mais que a média.
- Nos dois textos Markdown, o método extrativo empata ou fica pouco acima da linha
  de base (que pega o começo do texto). No PDF de exemplo, fica abaixo dela.
  Ou seja: **a seleção de frases atual ainda não prova ganho** sobre simplesmente
  ler o começo do documento. Esse é o próximo problema a resolver, antes de
  qualquer ajuste fino de proporção.
- Amostras pequenas: três documentos. Não há intervalo de confiança.
