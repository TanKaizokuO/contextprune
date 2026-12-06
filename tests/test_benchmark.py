import json
from pathlib import Path

import pytest

from contextprune import benchmark
from contextprune.types import Chunk, SearchHit


def _hit(path: str, symbol: str, text: str) -> SearchHit:
    return SearchHit(Chunk(path, "python", "function", symbol, 1, 1, text), 1.0, "vector")


def _queries(path: Path, items: list[dict[str, object]]) -> None:
    path.write_text("\n".join(json.dumps(item) for item in items), encoding="utf-8")


def test_metrics_and_pruned_context(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "a.py").write_text("def alpha():\n    pass\n", encoding="utf-8")
    (repo / "b.py").write_text("def beta():\n    pass\n", encoding="utf-8")
    queries = tmp_path / "queries.jsonl"
    _queries(
        queries,
        [
            {"query": "second", "expected": [{"path": "b.py", "symbol": "beta"}]},
            {"query": "wrong symbol", "expected": [{"path": "a.py", "symbol": "other"}]},
            {"query": "any symbol", "expected": [{"path": "a.py", "symbol": None}]},
        ],
    )
    hits = [_hit("a.py", "alpha", "aaaa"), _hit("b.py", "beta", "bbbbbb")]
    monkeypatch.setattr(benchmark, "_default_counter", lambda: len)
    monkeypatch.setattr(benchmark, "naive_vector", lambda store, query, k: hits)
    monkeypatch.setattr(benchmark, "hybrid", lambda store, query, k, **kwargs: hits)

    naive, hybrid, reranked = benchmark.run_benchmark(repo, queries, budget=4)
    assert naive.n_queries == 3
    assert naive.hit_at_5 == pytest.approx(2 / 3)
    assert naive.mrr == pytest.approx(0.5)
    assert naive.avg_tokens == 10
    assert naive.token_reduction_vs_naive == 0
    for result in (hybrid, reranked):
        assert result.hit_at_5 == pytest.approx(1 / 3)
        assert result.mrr == pytest.approx(1 / 3)
        assert result.avg_tokens == 4
        assert result.token_reduction_vs_naive == pytest.approx(0.6)

    only_hybrid = benchmark.run_benchmark(repo, queries, configs=("hybrid",), budget=4)
    assert only_hybrid == [hybrid]
    table = benchmark.render_markdown([naive, hybrid])
    assert "| Configuration | Queries | Hit@5 | MRR | Avg tokens | Reduction vs naive |" in table
    assert "| hybrid | 3 | 0.333 | 0.333 | 4.0 | 60.0% |" in table
    assert len(table.splitlines()) == 4


def test_hit_at_five_is_distinct_from_mrr(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "code.py").write_text("x = 1\n", encoding="utf-8")
    queries = tmp_path / "queries.jsonl"
    _queries(queries, [{"query": "target", "expected": [{"path": "target.py"}]}])
    hits = [_hit(f"{i}.py", "", "x") for i in range(5)] + [_hit("target.py", "", "x")]
    monkeypatch.setattr(benchmark, "_default_counter", lambda: len)
    monkeypatch.setattr(benchmark, "naive_vector", lambda store, query, k: hits[:k])
    result = benchmark.run_benchmark(repo, queries, configs=("naive",), k=6)[0]
    assert result.hit_at_5 == 0
    assert result.mrr == pytest.approx(1 / 6)


def test_missing_queries_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        benchmark.run_benchmark(tmp_path, tmp_path / "missing.jsonl")


def test_invalid_query_reports_line(tmp_path: Path) -> None:
    queries = tmp_path / "queries.jsonl"
    queries.write_text('\n{"query": 42}\n', encoding="utf-8")
    with pytest.raises(benchmark.QueryFileError, match=":2: query must be a string"):
        benchmark.run_benchmark(tmp_path, queries)
