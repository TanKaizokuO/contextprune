# Benchmark results

No benchmark results have been produced or verified for this table. The intended
comparison is on labelled queries from multiple real repositories; repository
revisions, query provenance, configuration and hardware must accompany measured
results.

| Configuration | Queries | Hit@5 | MRR | Avg tokens | Reduction vs naive |
| --- | --- | --- | --- | --- | --- |
| naive | not yet measured | not yet measured | not yet measured | not yet measured | not yet measured |
| hybrid | not yet measured | not yet measured | not yet measured | not yet measured | not yet measured |
| hybrid_rerank | not yet measured | not yet measured | not yet measured | not yet measured | not yet measured |

For a smoke run from the repository root:

```sh
uv run contextprune bench . benchmarks/queries/sample.jsonl --k 5 --budget 2000 --embedder hashing
```

This author-written smoke set and the hashing embedder are not representative
of real-world performance; see [README.md](README.md) before reporting results.
