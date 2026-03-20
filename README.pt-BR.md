# QueryArgus

Veja cada query. Não perca nada.

QueryArgus é uma biblioteca Python para rastrear queries SQL em requests, jobs, testes, comandos de CLI e funções comuns. Ela captura a execução das queries com contexto de negócio, persiste traces finalizados em formatos simples e amigáveis para análise offline e ajuda a identificar repetições, hotspots e possíveis sequências de N+1 sem obrigar sua aplicação a adotar um fluxo de observabilidade pesado.

[English documentation](https://github.com/matheuss0xf/queryargus/blob/main/README.md)

## Por que usar o QueryArgus

O comportamento do banco costuma ficar opaco conforme a aplicação cresce:

- N+1 entra em produção sem chamar atenção.
- Regressões de performance aparecem tarde.
- APMs genéricos mostram sintomas, mas não deixam claro o fluxo real das queries.
- Logs soltos raramente conectam a query com a request, job ou método de repositório que a disparou.

O QueryArgus existe para tornar o comportamento das queries visível, compreensível e acionável.

## O que ele faz

- Captura queries SQL por meio de adapters plugáveis.
- Associa queries a um trace raiz e a scopes de negócio aninhados.
- Infere um scope útil a partir do código chamador quando você não define um explicitamente.
- Funciona em apps HTTP, jobs, workers, testes e CLIs.
- Persiste traces finalizados em JSONL ou em memória.
- Gera relatórios offline em texto, JSON, HTML, badge SVG e resumo Markdown.
- Fornece fixtures de pytest e assertions voltadas a comportamento de queries.

## Instalação

Instale o pacote base:

```bash
pip install queryargus
```

Instale as integrações mais comuns:

```bash
pip install "queryargus[sqlalchemy,fastapi,testing]"
```

Extras disponíveis:

- `sqlalchemy`: instrumentação de `Engine` e `AsyncEngine` do SQLAlchemy.
- `psycopg`: instrumentação de conexões sync e async do psycopg 3.
- `asyncpg`: instrumentação de conexões asyncpg.
- `fastapi`: integração de middleware para FastAPI e Starlette.
- `testing`: plugin de pytest e helpers para testes.

## Início rápido

`setup()` é o ponto de entrada recomendado quando você quer configurar sinks, instrumentação de banco e integração com framework em uma linha:

```python
from fastapi import FastAPI
from sqlalchemy import create_engine
import queryargus

app = FastAPI()
engine = create_engine("sqlite:///app.db")

queryargus.setup(
    adapter=engine,
    framework=app,
    sink="jsonl",
)
```

Com isso:

- o adapter do SQLAlchemy passa a capturar queries automaticamente
- o middleware do FastAPI abre um trace por request
- os traces são gravados em `traces/queryargus.jsonl`

## Padrões principais de uso

### Tracing de requests em FastAPI ou Starlette

```python
from fastapi import FastAPI
from sqlalchemy import create_engine
import queryargus

app = FastAPI()
engine = create_engine("sqlite:///inventory.db")

queryargus.setup(adapter=engine, framework=app, sink="jsonl")
```

Cada request HTTP vira um trace raiz com nome como `GET /products`.

### Jobs, workers e funções de CLI

Use `@traced` quando a própria função for a unidade de trabalho:

```python
import queryargus

queryargus.setup(adapter=engine, sink="jsonl")

@queryargus.traced("billing.process_invoice")
def process_invoice(invoice_id: str) -> None:
    repository.load_invoice(invoice_id)
    service.apply_rules(invoice_id)
    repository.mark_processed(invoice_id)
```

Se já existir um trace ativo, `@traced` não abre outro trace raiz.

### Tracing manual

Use `start_trace()` quando um context manager fizer mais sentido que um decorator:

```python
from queryargus import start_trace, trace_scope

with start_trace("inventory.rebuild_projection"):
    with trace_scope("inventory_repository.load_snapshot"):
        repository.load_snapshot()
```

Comportamento importante:

- `start_trace()` levanta `NestedTraceError` se já existir um trace raiz ativo.
- `trace_scope()` funciona como no-op quando não há trace ativo.

### Scopes automáticos em repositórios e serviços

Instrumente uma classe:

```python
from queryargus import trace_methods

@trace_methods()
class StockRepository:
    def get_by_id(self, stock_id: str):
        ...

    def list_all(self):
        ...
```

Instrumente uma instância existente:

```python
from queryargus import instrument_object_methods

repository = instrument_object_methods(repository, namespace="products")
```

Assim você obtém labels de scope como `StockRepository.get_by_id` ou `products.list_all` nos relatórios.

## Adapters e integrações suportados

### SQLAlchemy

Auto-detectado por `setup(adapter=engine)` ou instalado explicitamente:

```python
from queryargus.adapters import instrument_sqlalchemy

instrument_sqlalchemy(engine)
```

### psycopg 3

```python
from queryargus.adapters import instrument_psycopg

conn = instrument_psycopg(conn)
```

### asyncpg

```python
from queryargus.adapters import instrument_asyncpg

conn = instrument_asyncpg(conn)
```

### FastAPI e Starlette

Auto-detectados por `setup(framework=app)` ou instalados explicitamente:

```python
from queryargus.integrations.fastapi import instrument_fastapi
from queryargus.integrations.starlette import instrument_starlette

instrument_fastapi(app)
instrument_starlette(app)
```

## Sinks

O QueryArgus inclui dois sinks nativos:

- `JsonlSink`: grava um trace serializado por linha em um arquivo JSONL
- `MemorySink`: mantém traces em memória para testes e experimentos locais

Exemplos:

```python
import queryargus

queryargus.setup(sink="jsonl")
queryargus.setup(sink="memory")
queryargus.setup(sink=[queryargus.MemorySink(), queryargus.JsonlSink("var/traces.jsonl")])
```

Quando você omite `sink`, o padrão é `JsonlSink("traces/queryargus.jsonl")`.

## Suporte para testes

Instale o extra de testes:

```bash
pip install "queryargus[testing]"
```

Fixtures de pytest expostas pelo entry point `pytest11`:

- `queryargus_memory_sink`
- `queryargus_trace`
- `queryargus_captured`

Helpers úteis:

```python
from queryargus.testing import (
    assert_all_queries_scoped,
    assert_max_duration_ms,
    assert_no_n_plus_one,
    assert_no_repeated_queries,
    assert_query_count_at_most,
    capture_queries,
)
```

Exemplo:

```python
def test_repository_is_efficient(queryargus_trace):
    repository.list_products()

    assert_query_count_at_most(queryargus_trace, 3)
    assert_no_n_plus_one(queryargus_trace)
```

## Relatórios offline

Gere um relatório offline dos traces coletados:

```bash
queryargus-report PATH [--format text|json|html|badge|summary] [--output OUTPUT]
```

Exemplos:

```bash
queryargus-report traces/queryargus.jsonl --format html
queryargus-report traces/queryargus.jsonl --format summary --output artifacts/queryargus-summary.md
queryargus-report traces/queryargus.jsonl --format badge --output artifacts/queryargus-coverage.svg
queryargus-report traces/queryargus.jsonl --format badge --badge-type n-plus-one --output artifacts/queryargus-n-plus-one.svg
```

Visões Analíticas (`--format`):

- `html`: **Visão Analítica**: Relatório interativo completo para navegação profunda, análise de hotspots e N+1. (Recomendado para uso local)
- `summary`: **Visão de Code Review**: Resumo em Markdown ideal para comentários de Pull Request ou logs de CI.
- `badge`: **Visão de Status**: Badge visual para exibir a porcentagem de cobertura em READMEs. Use `--badge-type n-plus-one` para gerar um badge de N+1.
- `text`: **Visão de Terminal**: Resumo rápido para conferência imediata no console.
- `json`: **Visão de Dados**: Payload estruturado completo para integrações e automações.

Comportamento da saída:
- `<input_stem>_queryargus_report`
- Para `html`, `--output` é um diretório.
- Para `summary` e `badge`, `--output` é um caminho de arquivo.

O relatório HTML inclui resumo de cobertura, detalhamento por entrypoint, análise de hotspots e detecção de N+1.

## Arquivos do projeto

- Guia em inglês: `README.md`
- Guia em Português do Brasil: `README.pt-BR.md`
- Guia de contribuição: `CONTRIBUTING.md`
- Histórico de mudanças: `CHANGELOG.md`

## Compatibilidade

- Python `>=3.10,<3.15`
- Pacote tipado (`py.typed` incluído)
- Fluxo offline-first com JSONL por padrão
- Projetado para código de aplicação, testes e pipelines de CI

## Status do projeto

O pacote está pronto para uso profissional inicial e para distribuição, com uma API pública pequena de propósito. O foco desta release é captura confiável de traces, análise orientada por scopes e geração de relatórios offline.
