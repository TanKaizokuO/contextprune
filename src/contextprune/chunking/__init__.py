"""Syntax-aware chunks with a line-window fallback for unparseable files."""

from pathlib import PurePosixPath

import tree_sitter_go
import tree_sitter_javascript
import tree_sitter_python
import tree_sitter_typescript
from tree_sitter import Language, Node, Parser

from contextprune.types import Chunk

_EXTENSIONS = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".go": "go",
}


def detect_language(path: str) -> str | None:
    return _EXTENSIONS.get(PurePosixPath(path).suffix.lower())


def _parse(path: str, text: str) -> Node | None:
    suffix = PurePosixPath(path).suffix.lower()
    if suffix == ".py":
        grammar = tree_sitter_python.language()
    elif suffix in {".js", ".jsx", ".mjs"}:
        grammar = tree_sitter_javascript.language()
    elif suffix == ".ts":
        grammar = tree_sitter_typescript.language_typescript()
    elif suffix == ".tsx":
        grammar = tree_sitter_typescript.language_tsx()
    elif suffix == ".go":
        grammar = tree_sitter_go.language()
    else:
        return None
    root = Parser(Language(grammar)).parse(text.encode("utf-8")).root_node
    return None if root.has_error else root


def _end_line(node: Node) -> int:
    return node.end_point.row + (1 if node.end_point.column else 0)


def _definition(node: Node) -> Node:
    if node.type in {"decorated_definition", "export_statement"}:
        definition = node.child_by_field_name("definition") or node.child_by_field_name(
            "declaration"
        )
        if definition is not None:
            return definition
    return node


def _kind(node: Node) -> str | None:
    if node.type in {
        "function_definition",
        "function_declaration",
        "generator_function_declaration",
    }:
        return "function"
    if node.type in {"class_definition", "class_declaration", "abstract_class_declaration"}:
        return "class"
    if node.type == "method_declaration" or node.type == "method_definition":
        return "method"
    if node.type in {"interface_declaration", "type_alias_declaration", "enum_declaration"}:
        return "type"
    if node.type == "type_declaration":
        return "type"
    return None


def _name(node: Node, data: bytes) -> str:
    name = node.child_by_field_name("name")
    if name is None and node.type == "type_declaration":
        name = next(
            (
                c.child_by_field_name("name")
                for c in node.named_children
                if c.child_by_field_name("name") is not None
            ),
            None,
        )
    return data[name.start_byte : name.end_byte].decode("utf-8") if name else ""


def chunk_file(path: str, text: str) -> list[Chunk]:
    lines = text.splitlines(keepends=True)
    if not lines:
        return []
    language = detect_language(path)
    root = _parse(path, text) if language else None
    if root is None:
        return [
            Chunk(
                path,
                "text",
                "lines",
                "",
                i + 1,
                min(i + 80, len(lines)),
                "".join(lines[i : i + 80]),
            )
            for i in range(0, max(1, len(lines) - 10), 70)
        ]

    assert language is not None
    data = text.encode("utf-8")
    chunks: list[Chunk] = []

    def emit(kind: str, symbol: str, start: int, end: int, node: Node | None = None) -> None:
        if start > end or not "".join(lines[start - 1 : end]).strip():
            return
        # Prefer syntax boundaries, descending through wrappers and bodies where necessary.
        boundaries: set[int] = set()
        if node is not None:

            def collect(current: Node) -> None:
                for child in current.named_children:
                    row = child.start_point.row + 1
                    if start < row <= end:
                        boundaries.add(row)
                    collect(child)

            collect(node)
        current = start
        while current <= end:
            if end - current + 1 <= 120:
                last = end
            else:
                choices = [b - 1 for b in boundaries if current < b <= current + 120]
                last = max(choices, default=min(current + 119, end))
            chunks.append(
                Chunk(
                    path, language, kind, symbol, current, last, "".join(lines[current - 1 : last])
                )
            )
            current = last + 1

    def methods(class_node: Node, prefix: str) -> None:
        body = class_node.child_by_field_name("body")
        if body is None:
            return
        for wrapper in body.named_children:
            node = _definition(wrapper)
            kind = _kind(node)
            name = _name(node, data)
            if not name:
                continue
            symbol = f"{prefix}.{name}"
            if kind in {"function", "method"}:
                emit("method", symbol, wrapper.start_point.row + 1, _end_line(wrapper), wrapper)
            elif kind == "class":
                emit("class", symbol, wrapper.start_point.row + 1, _end_line(wrapper), wrapper)
                methods(node, symbol)

    pending = 1
    for wrapper in root.named_children:
        node = _definition(wrapper)
        kind = _kind(node)
        name = _name(node, data)
        if kind is None or not name:
            continue
        start = wrapper.start_point.row + 1
        emit("block", "", pending, start - 1)
        if kind == "method" and language == "go":
            receiver = node.child_by_field_name("receiver")
            if receiver is not None:
                type_node = next(
                    (
                        c.child_by_field_name("type")
                        for c in receiver.named_children
                        if c.child_by_field_name("type") is not None
                    ),
                    None,
                )
                if type_node is not None:
                    receiver_type = (
                        data[type_node.start_byte : type_node.end_byte].decode().lstrip("*")
                    )
                    name = f"{receiver_type}.{name}"
        end = _end_line(wrapper)
        emit(kind, name, start, end, wrapper)
        if kind == "class":
            methods(node, name)
        pending = end + 1
    emit("block", "", pending, len(lines))
    return chunks
