"""Incremental repository indexing."""

import hashlib
import os
import time
from dataclasses import dataclass
from pathlib import Path

from .chunking import chunk_file
from .chunking.imports import extract_imports, resolve_import
from .store import Store

_IGNORED_DIRS = {".git", ".venv", ".contextprune", "node_modules", "dist", "build", "__pycache__"}
_MAX_BYTES = 1_000_000


@dataclass(frozen=True)
class IndexReport:
    files_indexed: int
    files_unchanged: int
    files_removed: int
    chunks: int
    loc: int
    seconds: float


def index_repo(repo: Path, store: Store) -> IndexReport:
    started = time.perf_counter()
    root = repo.resolve()
    if not root.is_dir():
        raise ValueError(f"not a repository directory: {repo}")
    db_file = store.db.execute("PRAGMA database_list").fetchone()[2]
    db_path = Path(db_file).resolve() if db_file else None
    old = store.file_hashes()
    candidates: dict[str, tuple[str, str]] = {}
    loc = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in _IGNORED_DIRS)
        for filename in sorted(files):
            file = Path(directory) / filename
            if file.is_symlink() or (
                db_path is not None
                and file.resolve()
                in {
                    db_path,
                    Path(f"{db_path}-wal"),
                    Path(f"{db_path}-shm"),
                    Path(f"{db_path}-journal"),
                }
            ):
                continue
            try:
                if file.stat().st_size > _MAX_BYTES:
                    continue
                data = file.read_bytes()
                if len(data) > _MAX_BYTES or b"\0" in data:
                    continue
                text = data.decode("utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            path = file.relative_to(root).as_posix()
            digest = hashlib.sha256(data).hexdigest()
            candidates[path] = (digest, text if old.get(path) != digest else "")
            loc += len(text.splitlines())

    known_paths = set(candidates)
    indexed = unchanged = 0
    for path, (digest, text) in candidates.items():
        if old.get(path) == digest:
            unchanged += 1
            continue
        chunks = chunk_file(path, text)
        imports = [
            (spec, resolve_import(path, spec, known_paths)) for spec in extract_imports(path, text)
        ]
        store.replace_file(path, digest, chunks, imports)
        indexed += 1
    removed = set(old) - known_paths
    for path in sorted(removed):
        store.remove_file(path)
    store.refresh_imports(known_paths)
    return IndexReport(
        indexed,
        unchanged,
        len(removed),
        store.stats()["chunks"],
        loc,
        time.perf_counter() - started,
    )
