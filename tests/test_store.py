from collections.abc import Sequence

import pytest

from contextprune.embeddings import HashingEmbedder
from contextprune.store import Store
from contextprune.types import Chunk


def chunk(path: str, symbol: str, text: str) -> Chunk:
    return Chunk(path, "python", "function", symbol, 1, 1, text)


def test_search_symbols_imports_and_removal() -> None:
    with Store(embedder=HashingEmbedder()) as store:
        store.replace_file(
            "a.py", "a", [chunk("a.py", "Thing.render", "render render widget")], [("b", "b.py")]
        )
        store.replace_file("b.py", "b", [chunk("b.py", "other", "render unrelated")])
        assert store.bm25("render", 2)[0].chunk.path == "a.py"
        assert store.bm25("render(foo)::", 2)
        assert store.bm25("::()", 2) == []
        assert store.vector_search("widget render render", 1)[0].chunk.path == "a.py"
        assert store.by_symbol("render")[0].symbol == "Thing.render"
        assert store.by_symbol("Thing.render")[0].path == "a.py"
        assert store.imports_of("a.py") == ["b.py"]
        assert store.importers_of("b.py") == ["a.py"]
        assert store.stats() == {"files": 2, "chunks": 2}
        store.remove_file("a.py")
        assert store.bm25("widget", 2) == []
        assert store.importers_of("b.py") == []
        assert store.file_hashes() == {"b.py": "b"}


def test_replace_file_rolls_back_all_index_changes_on_error() -> None:
    class FailingEmbedder(HashingEmbedder):
        fail = False

        def embed(self, texts: Sequence[str]) -> list[list[float]]:
            vectors = super().embed(texts)
            if self.fail:
                vectors[-1][0] = 1e100
            return vectors

    embedder = FailingEmbedder()
    with Store(embedder=embedder) as store:
        original = chunk("a.py", "old", "old content")
        store.replace_file("a.py", "oldhash", [original], [("old", "b.py")])
        embedder.fail = True
        with pytest.raises(OverflowError):
            store.replace_file(
                "a.py",
                "newhash",
                [
                    chunk("a.py", "first", "first content"),
                    chunk("a.py", "new", "new content"),
                ],
            )
        assert store.file_hashes() == {"a.py": "oldhash"}
        assert store.by_symbol("old") == [original]
        assert store.bm25("old", 1)[0].chunk == original
        assert store.by_symbol("first") == []
        assert store.imports_of("a.py") == ["b.py"]
