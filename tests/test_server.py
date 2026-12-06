"""Integration tests for the in-memory MCP transport."""

import asyncio
from pathlib import Path
from typing import Any

from fastmcp import Client

from contextprune.embeddings import HashingEmbedder
from contextprune.indexer import index_repo
from contextprune.server import create_server
from contextprune.store import Store


def _index_fixture(repo: Path, store: Store) -> None:
    (repo / "maths.py").write_text(
        "class Calculator:\n"
        "    def add_numbers(self, first, second):\n"
        "        return first + second\n\n"
        "def multiply_numbers(first, second):\n"
        "    return first * second\n",
        encoding="utf-8",
    )
    (repo / "consumer.py").write_text(
        "from maths import Calculator\n\n"
        "def calculate_total(first, second):\n"
        "    return Calculator().add_numbers(first, second)\n",
        encoding="utf-8",
    )
    (repo / "other.py").write_text(
        "def unrelated_weather():\n    return 'sunshine'\n", encoding="utf-8"
    )
    index_repo(repo, store)


def _results(result: Any) -> list[dict[str, Any]]:
    assert not result.is_error
    assert result.structured_content is not None
    return result.structured_content["result"]


def test_tools_and_input_schemas(tmp_path: Path) -> None:
    async def check() -> None:
        with Store(embedder=HashingEmbedder()) as store:
            _index_fixture(tmp_path, store)
            async with Client(create_server(store)) as client:
                tools = {tool.name: tool for tool in await client.list_tools()}
                assert set(tools) == {"search_code", "get_symbol", "related_files"}
                search = tools["search_code"].inputSchema
                assert set(search["properties"]) == {"query", "budget", "k"}
                assert search["required"] == ["query"]
                assert search["properties"]["budget"]["default"] == 2000
                assert search["properties"]["k"]["default"] == 10
                assert tools["get_symbol"].inputSchema["required"] == ["name"]
                assert tools["related_files"].inputSchema["required"] == ["path"]

    asyncio.run(check())


def test_search_and_symbol_lookup(tmp_path: Path, monkeypatch: Any) -> None:
    # A deterministic offline counter makes the budget assertion independent of model downloads.
    monkeypatch.setattr("contextprune.pruner._default_counter", lambda: len)

    async def check() -> None:
        with Store(embedder=HashingEmbedder()) as store:
            _index_fixture(tmp_path, store)
            async with Client(create_server(store)) as client:
                hits = _results(
                    await client.call_tool(
                        "search_code", {"query": "multiply_numbers", "budget": 100, "k": 5}
                    )
                )
                assert hits[0]["symbol"] == "multiply_numbers"
                assert hits[0]["path"] == "maths.py"
                assert set(hits[0]) == {
                    "path",
                    "symbol",
                    "kind",
                    "start_line",
                    "end_line",
                    "score",
                    "text",
                }
                assert sum(len(hit["text"]) for hit in hits) <= 100
                assert (
                    _results(
                        await client.call_tool(
                            "search_code", {"query": "multiply_numbers", "budget": 0}
                        )
                    )
                    == []
                )
                qualified = _results(
                    await client.call_tool("get_symbol", {"name": "Calculator.add_numbers"})
                )
                suffix = _results(await client.call_tool("get_symbol", {"name": "add_numbers"}))
                assert qualified == suffix
                assert qualified[0]["symbol"] == "Calculator.add_numbers"
                assert _results(await client.call_tool("get_symbol", {"name": "absent"})) == []

    asyncio.run(check())


def test_related_files_import_graph_and_retrieval(tmp_path: Path) -> None:
    async def check() -> None:
        with Store(embedder=HashingEmbedder()) as store:
            _index_fixture(tmp_path, store)
            async with Client(create_server(store)) as client:
                importer = _results(
                    await client.call_tool("related_files", {"path": "consumer.py"})
                )
                imported = _results(await client.call_tool("related_files", {"path": "maths.py"}))
                assert any(
                    row["path"] == "maths.py" and row["reason"] == "imports" for row in importer
                )
                assert any(
                    row["path"] == "consumer.py" and row["reason"] == "imported_by"
                    for row in imported
                )
                assert any(
                    row["path"] == "maths.py" and row["reason"] == "co_retrieved"
                    for row in importer
                )
                assert all(set(row) == {"path", "reason", "score"} for row in importer + imported)
                assert (
                    _results(await client.call_tool("related_files", {"path": "missing.py"})) == []
                )

    asyncio.run(check())
