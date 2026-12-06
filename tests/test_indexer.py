from pathlib import Path

from contextprune.embeddings import HashingEmbedder
from contextprune.indexer import index_repo
from contextprune.store import Store


def test_incremental_index_and_skipped_files(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("def alpha():\n    return 1\n")
    (tmp_path / "b.py").write_text("def beta():\n    return 2\n")
    for directory in (".git", "node_modules", ".venv", "dist", "build", "__pycache__"):
        ignored = tmp_path / directory
        ignored.mkdir()
        (ignored / "ignored.py").write_text("ignored text")
    (tmp_path / "binary.bin").write_bytes(b"binary\x00data")
    (tmp_path / "large.txt").write_bytes(b"x" * 1_000_001)
    with Store(embedder=HashingEmbedder()) as store:
        first = index_repo(tmp_path, store)
        assert (first.files_indexed, first.files_unchanged, first.files_removed) == (2, 0, 0)
        assert first.chunks == store.stats()["chunks"]
        assert first.loc == 4
        unchanged = index_repo(tmp_path, store)
        assert (unchanged.files_indexed, unchanged.files_unchanged, unchanged.files_removed) == (
            0,
            2,
            0,
        )
        (tmp_path / "a.py").write_text("def changed():\n    return 3\n")
        (tmp_path / "b.py").unlink()
        (tmp_path / "c.py").write_text("def gamma():\n    return 4\n")
        changed = index_repo(tmp_path, store)
        assert (changed.files_indexed, changed.files_unchanged, changed.files_removed) == (2, 0, 1)
        assert set(store.file_hashes()) == {"a.py", "c.py"}
        assert store.by_symbol("alpha") == []
        assert store.by_symbol("changed")


def test_import_graph_updates_when_target_is_added_or_removed(tmp_path: Path) -> None:
    (tmp_path / "main.ts").write_text('import { thing } from "./other";\nthing();\n')
    with Store(embedder=HashingEmbedder()) as store:
        index_repo(tmp_path, store)
        assert store.imports_of("main.ts") == []
        target = tmp_path / "other.ts"
        target.write_text("export const thing = () => 1;\n")
        report = index_repo(tmp_path, store)
        assert report.files_unchanged == 1
        assert store.imports_of("main.ts") == ["other.ts"]
        assert store.importers_of("other.ts") == ["main.ts"]
        target.unlink()
        index_repo(tmp_path, store)
        assert store.imports_of("main.ts") == []
