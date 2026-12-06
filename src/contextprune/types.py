"""Shared data structures and interfaces for code retrieval."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Chunk:
    path: str
    language: str
    kind: str
    symbol: str
    start_line: int
    end_line: int
    text: str


@dataclass(frozen=True)
class SearchHit:
    chunk: Chunk
    score: float
    source: str


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return L2-normalized vectors for the input texts."""
        ...


class Reranker(Protocol):
    def rerank(self, query: str, hits: Sequence[SearchHit], top_k: int) -> list[SearchHit]:
        """Return reranked hits for the query."""
        ...


TokenCounter = Callable[[str], int]
