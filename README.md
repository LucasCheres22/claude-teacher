# claude-teacher

Transforma textos grandes e complexos (livros, artigos científicos em PDF, bases de dados e dados brutos) em arquivos **Markdown compactos, completos e fáceis de ler para IA**, preservando o contexto e os padrões essenciais do conhecimento original.

> Status: as fases 1 a 4 têm código e testes. A fase 2 tem condensação extrativa; o provedor com LLM ainda não foi testado contra a API real. A fase 5 começou com um harness de benchmarks. O OCR existe como wrapper, mas ainda não foi testado com ocrmypdf real. O escopo, o levantamento e o roadmap estão abaixo.

## Comandos

```bash
claude-teacher pack livro.pdf -o saida/                  # pacote em camadas
claude-teacher pack livro.pdf -o saida/ --condense 0.3   # também gera CORE.md (30% das frases)
claude-teacher pack dados.csv -o saida/                  # gera PATTERNS.md (CSV ou SQLite)
claude-teacher pack escaneado.pdf -o saida/ --ocr        # OCR com OCRmyPDF, se instalado
claude-teacher verify livro.pdf saida/                   # confere se nenhum conteúdo se perdeu
```

- `--condense` com o provedor padrão `extractive` não usa rede. Com `--provider claude`, instale `pip install -e ".[llm]"`, defina `ANTHROPIC_API_KEY` e saiba que cada seção gera uma chamada paga.
- `CORE.md` traz a página de origem de cada frase, no formato `(p. N)`.
- `PATTERNS.md` traz tipo, nulos, valores distintos, mínimo e máximo por coluna, e correlações fortes entre colunas numéricas.
- `verify` compara o texto normalizado da fonte com as seções, confere as contagens do índice e detecta arquivos antigos na pasta.
- Benchmarks: `benchmarks/README.md`.

## Uso (Fase 1)

```bash
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"   # Windows; no Linux/macOS use .venv/bin/pip
claude-teacher pack caminho/do/livro.pdf -o saida/ --title "Título do livro"
```

Saída: `INDEX.md` (sumário com contagem de palavras), um arquivo por seção e `llms.txt`.

Conversão de PDF (padrão `--backend auto`, pdfminer.six, sem PyTorch e sem modelos):
  - títulos por tamanho de fonte ou por negrito em linha inteira; numeração (`1.`, `1.1`) define o nível;
  - cabeçalhos e rodapés: só são removidos quando estão nas margens da página (10% superiores ou inferiores) e se repetem, com texto idêntico, em pelo menos metade das páginas. Perguntas repetidas no meio da página são preservadas;
  - números de página ("3", "Página 3 / 40") são removidos;
  - texto vertical (laterais de arXiv, marcas d'água) e letras isoladas são ignorados;
  - tabelas com linhas de grade vêm do pdfplumber; tabelas sem bordas, do nosso detector de alinhamento.

Entradas de texto:
  - `.md` e `.txt` aceitam UTF-8 (com ou sem BOM) e cp1252. Não removemos linhas por repetição: um dado repetido pode ser informação.
  - Um código dentro de bloco cercado por ``` não gera seções, mesmo que tenha linhas que começam com `#`.

Pacote:
  - Antes de gerar, a pasta de saída é limpa dos arquivos gerados por uma execução anterior (`NN-*.md`, `INDEX.md`, `llms.txt`).
  - Fonte sem texto utilizável ou PDF sem texto (escaneado) sai com erro e código 1, em vez de gerar um pacote vazio.
  - `--min-words` (padrão 30 na CLI): seções menores que isso viram um subtítulo `####` da seção anterior, em vez de um arquivo próprio. Evita centenas de arquivos com rótulos curtos, como sigla de centro ou "Year" em tabela.
- Exemplo versionado: `examples/apostila-exemplo.pdf`, gerado por `examples/make_sample_pdf.py`. Produz um título `#`, capítulos `##`, subtítulos em negrito `###` e uma tabela.
- Limites conhecidos:
  - Não há OCR: PDFs escaneados dão erro. Aplique OCR antes (por exemplo, [OCRmyPDF](https://github.com/ocrmypdf/OCRmyPDF)).
  - PDFs protegidos por senha dão erro; a CLI não tenta quebrar a proteção.
  - Texto em duas colunas alinhadas pode ser lido como tabela.
  - A ordem de leitura segue o pdfminer, então layouts complexos podem sair embaralhados.
  - Títulos em negrito que terminam com ponto não são detectados.
  - Células com várias linhas quebram a tabela.
  - Numeração de cabeçalho que muda de página para página (ex.: "Capítulo 3 · Apostila") não é removida, porque só repetições exatas contam.
- Outros formatos (DOCX, PPTX, HTML...) usam MarkItDown, instalado com `pip install -e ".[office]"`.

Dependências novas, todas MIT:
- [pdfplumber](https://github.com/jsvine/pdfplumber): lê tabelas com linhas de grade. Não usamos a estratégia por texto dele, porque ela trata texto corrido como tabela. Tabelas sem bordas continuam com o nosso detector de alinhamento.
- [tiktoken](https://github.com/openai/tiktoken): conta tokens no `INDEX.md`. Usa o tokenizer `cl100k_base`, que não é o do Claude, então o número serve para comparar tamanhos, não para garantir limites. Sem internet na primeira execução, cai para uma estimativa por palavras, que é informada no próprio índice.

Decisão: o Docling foi testado e descartado como dependência padrão, porque puxa o PyTorch e baixa modelos na primeira execução (cerca de 2,5 min neste teste).

## Problema

- Livros e artigos em PDF são longos, e o texto bruto desperdiça tokens com cabeçalhos, rodapés, números de página e quebras de linha.
- Resumos comuns perdem detalhes, citações e a estrutura do argumento.
- Dados brutos (CSV, SQL, logs) não carregam significado sem um perfil estatístico e uma descrição semântica.

## Objetivo

Gerar, a partir de uma fonte, um pacote de Markdown em camadas:

1. `INDEX.md`: mapa do conhecimento (temas, hierarquia, onde achar cada coisa).
2. `CORE.md`: conceitos, definições, fatos e resultados essenciais, com referência à página ou seção de origem.
3. Arquivos por seção ou tema, com resumo hierárquico e detalhes sob demanda.
4. `PATTERNS.md` (para dados): padrões, distribuições e relações detectadas.

Princípios: cada camada pode ser lida sozinha. Rastreio para a página de origem é objetivo, mas **ainda não está implementado**.

## Levantamento de projetos existentes

Pesquisa feita em 28/12/2026 por três subagentes. Estrelas e datas aproximadas, conferidas na página do GitHub no momento da busca.

| Papel na arquitetura | Projeto | Licença | Como usamos |
|---|---|---|---|
| Ingestão de PDF/livros | [opendatalab/MinerU](https://github.com/opendatalab/MinerU) (~88k) | Licença própria baseada em Apache-2.0, com condições extras | Referência de qualidade. Revisar a licença antes de reaproveitar código |
| Ingestão de PDF/livros | [docling-project/docling](https://github.com/docling-project/docling) (~72k) | MIT | Candidato principal para layout, tabelas e ordem de leitura |
| Ingestão de PDF/livros | [datalab-to/marker](https://github.com/datalab-to/marker) (~41k) | Código Apache-2.0; pesos do modelo com restrição comercial | Referência; cuidado com os pesos |
| Ingestão leve | [microsoft/markitdown](https://github.com/microsoft/markitdown) (~205k) | MIT | Fallback simples para formatos variados |
| PDF para Markdown limpo | [iamarunbrahma/pdf-to-markdown](https://github.com/iamarunbrahma/pdf-to-markdown) (~219) | MIT | Heurísticas de cabeçalho e colunas |
| Compactação de Markdown para IA | [mensfeld/llm-docs-builder](https://github.com/mensfeld/llm-docs-builder) (~96) | MIT | Remove ruído e duplicatas, gera llms.txt com contagem de tokens. Modelo mais próximo do objetivo |
| Empacotamento | [yamadashy/repomix](https://github.com/yamadashy/repomix) (~30k) | MIT | Modelo para um pacote único com contagem de tokens e modo de compressão |
| Formato de saída | [robbrad/llmstxt-generator-github-action](https://github.com/robbrad/llmstxt-generator-github-action) | MIT | Padrão llms.txt e automação em CI |
| Compressão de prompt | [microsoft/LLMLingua](https://github.com/microsoft/LLMLingua) (~7k) | MIT | Motor opcional para reduzir tokens sem perder muito sentido |
| Unidades de conhecimento | [aiming-lab/SimpleMem](https://github.com/aiming-lab/SimpleMem) (~3,9k) | MIT | Inspiração para o formato de fatos compactos |
| Resumo hierárquico | [Leonard907/CAHM](https://github.com/Leonard907/CAHM) | MIT | Estratégia de dividir e fundir resumos em documentos longos |
| Resumo estruturado | [ExtensityAI/summarize-lib](https://github.com/ExtensityAI/summarize-lib) | MIT (README) | Referência de resumos em JSON com esquema |
| Esquemas de banco | [tordrt/LLMSchema](https://github.com/tordrt/LLMSchema), [DimonSmart/DbSketch](https://github.com/DimonSmart/DbSketch), [vsizaniuk/dbmd](https://github.com/vsizaniuk/dbmd) | MIT | Formato de documentação de esquemas em Markdown |
| Perfilamento de dados | [ydata-profiling](https://github.com/ydataai/ydata-profiling) (~13,8k) | MIT | Motor estatístico para o módulo de dados |

### Lacuna identificada

Nenhum projeto encontrado combina **ingestão de PDF e livros + resumo hierárquico + saída em Markdown compacto e rastreável**. Os blocos existem separadamente, mas a camada de condensação e a reconstrução de padrões a partir de dados brutos ainda precisam ser construídas. É aí que o projeto se diferencia.

## Arquitetura proposta

```
fonte (PDF, livro, artigo, CSV, SQL)
  -> ingestão       (docling / markitdown; MinerU como opcional)
  -> normalização   (remove ruído, cabeçalhos repetidos, duplicatas)
  -> segmentação    (capítulos, seções, tabelas, esquemas)
  -> condensação    (resumo hierárquico por seção, fatos com referência de origem)
  -> padrões        (ydata-profiling para dados; extração de conceitos para texto)
  -> empacotamento  (INDEX.md, CORE.md, arquivos temáticos, llms.txt)
  -> verificação    (planejado: nenhum conteúdo do original some no pacote)
```

## Roadmap

1. **Fase 0 (agora):** definir licença, nome e escopo; escolher a linguagem (Python é a sugestão mais simples para o ecossistema de PDF e dados).
2. **Fase 1:** CLI que converte um PDF ou livro em pacote Markdown em camadas (`INDEX.md` e seções), sem condensação ainda.
3. **Fase 2:** condensação hierárquica com resumos por seção e referência à origem; modo sem LLM e modo com LLM (provedor configurável).
4. **Fase 3:** módulo de dados (CSV e SQL) com perfilamento e `PATTERNS.md`.
5. **Fase 4:** verificação de cobertura e de perda de contexto em um conjunto de testes com documentos conhecidos.
6. **Fase 5:** publicação no GitHub com guia de contribuição, exemplos e licença definida.

## Decisões em aberto

- **Licença:** sugerimos MIT, para compatibilidade com a maioria das dependências. Evitar incorporar código sob AGPL (pymupdf4llm) ou com restrição comercial (pesos do marker).
- **Nome definitivo** e organização no GitHub.
- **Dependência de LLM:** obrigatória ou opcional? Sugerimos opcional, com um modo determinístico.

## Contribuir

O código está em `src/` e os testes em `tests/` (`python -m pytest`). Ideias, casos de uso e PDFs de teste com licença aberta são bem-vindos nas issues.
