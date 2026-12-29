# claude-teacher

Transforma textos grandes e complexos (livros, artigos científicos em PDF, bases de dados e dados brutos) em arquivos **Markdown compactos, completos e fáceis de ler para IA**, preservando o contexto e os padrões essenciais do conhecimento original.

> Status: **Fase 1 em andamento**. Já existe a CLI que gera o pacote em camadas (sem condensação ainda). O escopo, o levantamento e o roadmap estão abaixo.

## Uso (Fase 1)

```bash
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"   # Windows; no Linux/macOS use .venv/bin/pip
claude-teacher pack caminho/do/livro.pdf -o saida/ --title "Título do livro"
```

Saída: `INDEX.md` (sumário com contagem de palavras), um arquivo por seção e `llms.txt`.

Conversão de PDF:
- Padrão (`--backend auto`): lê o PDF com pdfminer.six (MIT), sem PyTorch e sem modelos. Ele:
  - detecta títulos por tamanho de fonte ou por negrito em linha inteira;
  - remove cabeçalhos e rodapés que se repetem em pelo menos metade das páginas (números de página são normalizados);
  - converte tabelas alinhadas em tabelas Markdown.
- Exemplo versionado: `examples/apostila-exemplo.pdf`, gerado por `examples/make_sample_pdf.py`. Produz um título `#`, capítulos `##`, subtítulos em negrito `###` e uma tabela.
- Limites conhecidos:
  - Texto em duas colunas alinhadas pode ser lido como tabela.
  - A ordem de leitura segue o pdfminer, então layouts complexos podem sair embaralhados.
  - Títulos em negrito que terminam com ponto não são detectados.
  - Células com várias linhas quebram a tabela.
  - Não há OCR: PDFs escaneados não têm texto para extrair.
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

Princípios: nada importante sai sem rastreio para a origem, e cada camada pode ser lida sozinha.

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
  -> verificação    (cobertura: cada seção do original tem representação no pacote)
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

Ainda não há código. Ideias, casos de uso e conjuntos de documentos de teste são bem-vindos nas issues, quando o repositório for publicado.
