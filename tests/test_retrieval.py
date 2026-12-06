import math
from unittest.mock import patch

import pytest

from contextprune.embeddings import HashingEmbedder
from contextprune.retrieval import LexicalReranker, hybrid, naive_vector, rrf
from contextprune.store import Store
from contextprune.types import Chunk, SearchHit


def chunk(path: str, symbol: str, text: str, start: int = 1) -> Chunk:
    return Chunk(
        path=path,
        language="python",
        kind="function",
        symbol=symbol,
        start_line=start,
        end_line=start,
        text=text,
    )


def hit(item: Chunk) -> SearchHit:
    return SearchHit(chunk=item, score=1.0, source="vector")


@pytest.fixture
def store() -> Store:
    db = Store(":memory:", HashingEmbedder())
    db.replace_file("target.py", "1", [chunk("target.py", "UniqueNeedle", "pass")])
    distractor = "UniqueNeedle " + "filler " * 100
    db.replace_file("other.py", "2", [chunk("other.py", "other", distractor)])
    return db


def test_rrf_math_and_span_deduplication() -> None:
    a = chunk("a.py", "a", "a")
    b = chunk("b.py", "b", "b")
    same_span = chunk("a.py", "different", "different text")
    result = rrf([[hit(a), hit(b), hit(same_span)], [hit(b), hit(a)]], k=10)
    assert [item.chunk for item in result] == [a, b]
    assert math.isclose(result[0].score, 1 / 11 + 1 / 12)
    assert math.isclose(result[1].score, 1 / 12 + 1 / 11)
    assert all(item.source == "rrf" for item in result)


def test_hybrid_rerank_finds_exact_symbol_over_vector(store: Store) -> None:
    query = "UniqueNeedle"
    assert naive_vector(store, query, 1)[0].chunk.path == "other.py"
    assert hybrid(store, query, 1)[0].chunk.path == "target.py"
    result = hybrid(store, query, 1, reranker=LexicalReranker())
    assert result[0].chunk.path == "target.py"
    assert result[0].source == "rerank"


def test_lexical_reranker_promotes_exact_qualified_symbol() -> None:
    distractor = hit(chunk("a.py", "other", "needle"))
    target = hit(chunk("b.py", "Thing.needle", "unrelated"))
    result = LexicalReranker().rerank("needle", [distractor, target], 1)
    assert result[0].chunk == target.chunk
    assert result[0].source == "rerank"


def test_limits_and_fetch_size(store: Store) -> None:
    with (
        patch.object(store, "bm25", wraps=store.bm25) as bm25,
        patch.object(store, "vector_search", wraps=store.vector_search) as vector,
    ):
        result = hybrid(store, "UniqueNeedle", 1, fetch_k=2)
        assert len(result) == 1
        bm25.assert_called_once_with("UniqueNeedle", 2)
        vector.assert_called_once_with("UniqueNeedle", 2)
    assert len(hybrid(store, "UniqueNeedle", 10, fetch_k=1)) <= 2
    assert hybrid(store, "UniqueNeedle", 0) == []
    assert hybrid(store, "UniqueNeedle", 1, fetch_k=0) == []
    assert naive_vector(store, "UniqueNeedle", 0) == []
    assert LexicalReranker().rerank("x", [], 0) == []
