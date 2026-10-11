# ContextPrune: plan

**One line:** an open-source MCP server that gives coding agents (Claude Code, Cursor) precise context from a codebase. It chunks code by syntax tree, runs hybrid retrieval, and prunes the result to a token budget.

**Budget:** ~28 h · **Window:** 4 → 31 Jan 2027 (about 7 h a week)
**Titles:** AI, Full Stack · **Spec:** `~/Code/Job_report/resume/projects_to_build.md` §4
**What it proves:** a package other developers install, with a published benchmark table. It's also the attachment for cold emails to devtools and agent-tooling companies.

---

## Stack

Python with FastMCP (recommended: matches the other projects and `linkdin_connector`), tree-sitter, SQLite FTS5 for BM25, a local embedding model, RRF plus a reranker, a benchmark script, GitHub Actions release to PyPI (and an npm wrapper that runs it via `uvx`, if time allows).

## Architecture (first draft)

```
contextprune index <repo> ──▶ tree-sitter parse (py, ts/js, go …)
                              ──▶ chunks = functions / classes / top-level blocks, with symbol + path metadata
                              ──▶ SQLite: FTS5 table (BM25) + embeddings table
MCP tools (stdio + HTTP):
  search_code(query, budget) ──▶ BM25 ∪ vector ──▶ RRF ──▶ rerank ──▶ token-budget pruner ──▶ chunks
  get_symbol(name)           ──▶ exact symbol lookup
  related_files(path)        ──▶ import graph + co-retrieval
```

## Scope

1. Syntax-tree-aware chunking for 3+ languages (Python, TypeScript/JavaScript, Go).
2. Hybrid retrieval with RRF, a reranker and a token-budget pruner.
3. MCP tools `search_code`, `get_symbol`, `related_files` over stdio and HTTP.
4. Benchmark on 3 real open-source repos: naive vector vs hybrid vs hybrid + rerank, scored with hit@5 and MRR. Publish the table.
5. Release automation, a thorough README, and a PR to the MCP server registry.

## Milestones

| # | Dates | Hours | Deliverable | Done when |
|---|---|---|---|---|
| M0 | 4–5 Jan | 3 | Skeleton, CI, `contextprune` CLI entry point, pick 3 benchmark repos | CI green; `uvx contextprune --help` works locally |
| M1 | 6–11 Jan | 8 | tree-sitter chunker for 3 languages, SQLite FTS5 + embeddings index, `index` command | Index time per 10K LOC recorded |
| M2 | 12–17 Jan | 7 | Retrieval (naive, hybrid, hybrid+rerank), pruner, the three MCP tools | Works from Claude Code via `.mcp.json` |
| M3 | 18–24 Jan | 6 | **Benchmark:** ~50 labelled queries per repo (query → expected file/symbol), results table | MRR, hit@5 and token reduction for all three configs |
| M4 | 25–31 Jan | 4 | PyPI release via GitHub Actions (trusted publishing), README with GIF, registry PR, launch post | Installable with `uvx contextprune`; the Definition of Done is ticked |

**If behind:** drop the npm wrapper and HTTP transport. Keep the benchmark, because it's the point.

## What to measure

| Metric | Note |
|---|---|
| MRR and hit@5 vs naive vector search | on 3 repos, stating the query-set size |
| Token reduction % | pruned context vs top-k naive chunks at equal hit@5 |
| Index time per 10K LOC | on your laptop, stating the hardware |
| Installs / downloads / stars | pypistats weekly; the number that goes on the resume later |

**Bullet:** "Published ContextPrune, an open-source MCP server for code retrieval that raised MRR from **A to B** over naive vector search on 3 repos while cutting context tokens by **X%**; **N installs** on PyPI and npm."

## Failure modes to write up honestly

- Labelled queries written by the author flatter the tool. Include some queries taken from real GitHub issues.
- Index goes stale as code changes; say whether you re-index incrementally (by file hash) or not.
- Languages without a tree-sitter grammar fall back to line-based chunks.

## Definition of Done

- [ ] One-line problem statement and architecture diagram
- [ ] Install works from a clean machine (`uvx contextprune`)
- [ ] 90-s GIF of Claude Code using it on a real repo
- [ ] Published benchmark table (3+ numbers)
- [ ] Failure modes / trade-offs section
- [ ] CI (lint, types, tests) and release workflow, with badges
- [ ] Small labelled commits merged through PRs
- [ ] Pushed with `/push-to-gh`, pinned, registry PR opened
