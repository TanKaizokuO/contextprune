"""The CLI remains usable without initializing retrieval dependencies."""

from pathlib import Path

import pytest

from contextprune.cli import main


@pytest.mark.parametrize(
    "args", [["--help"], ["index", "--help"], ["serve", "--help"], ["bench", "--help"]]
)
def test_help(args: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 0
    assert "usage:" in capsys.readouterr().out


@pytest.mark.parametrize("command", ["index", "serve", "bench"])
def test_unknown_embedder_rejected(command: str, capsys: pytest.CaptureFixture[str]) -> None:
    args = [command, "."]
    if command == "bench":
        args.append("queries.jsonl")
    with pytest.raises(SystemExit) as exc:
        main([*args, "--embedder", "unknown"])
    assert exc.value.code != 0
    assert "invalid choice" in capsys.readouterr().err


def test_serve_missing_index(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["serve", str(tmp_path)]) != 0
    message = capsys.readouterr().err
    assert "Index not found" in message
    assert "contextprune index" in message
    assert not (tmp_path / ".contextprune").exists()
