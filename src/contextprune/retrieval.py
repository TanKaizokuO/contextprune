"""Vector and lexical retrieval with reciprocal rank fusion and reranking."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import TYPE_CHECKING

from .store import Store
from .types import Reranker, SearchHit

if TYPE_CHECKING:
    from fastembed.rerank.cross_encoder import TextCrossEncoder


def rrf(rank_lists: Sequence[Sequence[SearchHit]], k: int = 60) -> list[SearchHit]:
    """Fuse ranked lists, counting a span at most once in each list."""
    if k < 0:
        raise ValueError("k must be non-negative")
    scores: dict[tuple[str, int, int], float] = {}
    chunks: dict[tuple[str, int, int], SearchHit] = {}
    for ranking in rank_lists:
        seen: set[tuple[str, int, int]] = set()
        for rank, hit in enumerate(ranking, 1):
            chunk = hit.chunk
            key = (chunk.path, chunk.start_line, chunk.end_line)
            if key in seen:
                continue
            seen.add(key)
            chunks.setdefault(key, hit)
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)
    return [
        SearchHit(chunk=chunks[key].chunk, score=score, source="rrf")
        for key, score in sorted(scores.items(), key=lambda item: -item[1])
    ]


def naive_vector(store: Store, query: str, k: int) -> list[SearchHit]:
    if k <= 0:
        return []
    return store.vector_search(query, k)


def hybrid(
    store: Store,
    query: str,
    k: int,
    *,
    reranker: Reranker | None = None,
    fetch_k: int = 50,
    rrf_k: int = 60,
) -> list[SearchHit]:
    if k <= 0 or fetch_k <= 0:
        return []
    hits = rrf([store.bm25(query, fetch_k), store.vector_search(query, fetch_k)], k=rrf_k)
    if reranker is not None:
        return reranker.rerank(query, hits, k)[:k]
    return hits[:k]


class LexicalReranker:
    """Rank by query-term coverage, favouring exact symbol names."""

    def rerank(self, query: str, hits: Sequence[SearchHit], top_k: int) -> list[SearchHit]:
        if top_k <= 0:
            return []
        terms = set(re.findall(r"\w+", query.casefold()))
        query_name = query.strip().casefold()
        ranked: list[SearchHit] = []
        for hit in hits:
            chunk = hit.chunk
            words = set(re.findall(r"\w+", f"{chunk.symbol} {chunk.path} {chunk.text}".casefold()))
            coverage = len(terms & words) / len(terms) if terms else 0.0
            symbol = chunk.symbol.casefold()
            exact = bool(query_name) and (
                query_name == symbol or query_name == symbol.rsplit(".", 1)[-1]
            )
            ranked.append(SearchHit(chunk=chunk, score=coverage + float(exact), source="rerank"))
        ranked.sort(key=lambda hit: -hit.score)
        return ranked[:top_k]


class CrossEncoderReranker:
    """Load the optional cross-encoder model only when reranking is requested."""

    def __init__(self, model: str = "Xenova/ms-marco-MiniLM-L-6-v2") -> None:
        self.model = model
        self._encoder: TextCrossEncoder | None = None

    def rerank(self, query: str, hits: Sequence[SearchHit], top_k: int) -> list[SearchHit]:
        if top_k <= 0 or not hits:
            return []
        if self._encoder is None:
            from fastembed.rerank.cross_encoder import TextCrossEncoder

            self._encoder = TextCrossEncoder(model_name=self.model)
        scores = self._encoder.rerank(query, [hit.chunk.text for hit in hits])
        ranked = [
            SearchHit(chunk=hit.chunk, score=float(score), source="rerank")
            for hit, score in zip(hits, scores, strict=True)
        ]
        ranked.sort(key=lambda hit: -hit.score)
        return ranked[:top_k]
