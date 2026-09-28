# ContextPrune

An open-source MCP server that gives coding agents (Claude Code, Cursor) precise context from a codebase. It chunks code by syntax tree, runs hybrid retrieval, and prunes the result to a token budget.

> **Status:** in development (started 2 Oct 2026). The build plan is in [`PLAN.md`](PLAN.md). Development is scheduled for January 2027.

## Features (planned)

- Syntax-tree-aware chunking with tree-sitter (Python, TypeScript/JavaScript, Go)
- Hybrid retrieval: SQLite FTS5 (BM25) plus local embeddings, merged with RRF and reranked
- Token-budget pruner
- MCP tools `search_code`, `get_symbol` and `related_files`, over stdio and HTTP
- A published benchmark on 3 open-source repos: naive vector vs hybrid vs hybrid + rerank

## Install

```bash
uvx contextprune   # not published yet
```

## Benchmark

| Config | MRR | hit@5 | Context tokens |
|---|---|---|---|
| Naive vector | — | — | — |
| Hybrid (RRF) | — | — | — |
| Hybrid + rerank + prune | — | — | — |
