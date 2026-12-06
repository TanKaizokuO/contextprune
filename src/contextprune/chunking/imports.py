"""Extract import specifiers and resolve repository-relative imports."""

import ast
import posixpath

from tree_sitter import Node

from contextprune.chunking import _parse, detect_language


def extract_imports(path: str, text: str) -> list[str]:
    language = detect_language(path)
    if language == "python":
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return []
        result: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                result.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                prefix = "." * node.level + (node.module or "")
                if node.module:
                    result.append(prefix)
                else:
                    result.extend(prefix + alias.name for alias in node.names)
        return result

    root = _parse(path, text)
    if root is None:
        return []
    data = text.encode("utf-8")
    specs: list[str] = []

    def string_value(node: Node) -> str:
        return data[node.start_byte : node.end_byte].decode("utf-8")[1:-1]

    def visit(node: Node) -> None:
        if language in {"javascript", "typescript"}:
            if node.type in {"import_statement", "export_statement"}:
                source = node.child_by_field_name("source")
                if source is not None:
                    specs.append(string_value(source))
            elif node.type == "call_expression":
                function = node.child_by_field_name("function")
                args = node.child_by_field_name("arguments")
                if (
                    function is not None
                    and args is not None
                    and data[function.start_byte : function.end_byte] == b"require"
                    and len(args.named_children) == 1
                    and args.named_children[0].type == "string"
                ):
                    specs.append(string_value(args.named_children[0]))
        elif language == "go" and node.type == "import_spec":
            source = node.child_by_field_name("path")
            if source is not None:
                specs.append(string_value(source))
        for child in node.named_children:
            visit(child)

    visit(root)
    return specs


def resolve_import(importer: str, spec: str, known_paths: set[str]) -> str | None:
    language = detect_language(importer)
    if language == "python" and not spec.startswith("."):
        target = spec.replace(".", "/")
        absolute_candidates = (target + ".py", posixpath.join(target, "__init__.py"))
        for candidate in absolute_candidates:
            if candidate in known_paths:
                return candidate
        matches = [
            path
            for path in known_paths
            if any(path.endswith("/" + candidate) for candidate in absolute_candidates)
        ]
        if not matches:
            return None
        importer_parts = posixpath.dirname(importer).split("/")

        def rank(path: str) -> tuple[int, int, str]:
            common = 0
            for left, right in zip(importer_parts, posixpath.dirname(path).split("/")):
                if left != right:
                    break
                common += 1
            return (-common, len(path), path)

        return min(matches, key=rank)
    if language not in {"python", "typescript", "javascript"} or not spec.startswith("."):
        return None
    directory = posixpath.dirname(importer)
    candidates: tuple[str, ...]
    if language == "python":
        level = len(spec) - len(spec.lstrip("."))
        for _ in range(level - 1):
            directory = posixpath.join(directory, "..")
        target = posixpath.join(directory, spec[level:].replace(".", "/"))
        candidates = (target + ".py", posixpath.join(target, "__init__.py"))
    else:
        target = posixpath.join(directory, spec)
        extensions = (".ts", ".tsx", ".js", ".jsx", ".mjs")
        candidates = (
            target,
            *(target + ext for ext in extensions),
            *(posixpath.join(target, "index" + ext) for ext in extensions),
        )
    for candidate in candidates:
        normalized = posixpath.normpath(candidate)
        if normalized != ".." and not normalized.startswith("../") and normalized in known_paths:
            return normalized
    return None
