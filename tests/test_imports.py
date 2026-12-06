import pytest

from contextprune.chunking.imports import extract_imports, resolve_import


@pytest.mark.parametrize(
    ("path", "source", "expected"),
    [
        (
            "a.py",
            "import os, sys\nfrom .utils import item\nfrom .. import sibling\n",
            ["os", "sys", ".utils", "..sibling"],
        ),
        ("a.ts", "import {x} from './x';\nconst y = require('../y');\n", ["./x", "../y"]),
        ("a.js", "import 'pkg';\nconst x = require('./x');\n", ["pkg", "./x"]),
        (
            "a.go",
            'package main\nimport (\n "fmt"\n alias "example.org/pkg"\n)\n',
            ["fmt", "example.org/pkg"],
        ),
    ],
)
def test_extract_imports(path, source, expected):
    assert extract_imports(path, source) == expected


def test_resolve_relative_imports():
    paths = {"pkg/utils.py", "sibling.py", "web/x.ts", "web/ui/index.tsx"}
    assert resolve_import("pkg/main.py", ".utils", paths) == "pkg/utils.py"
    assert resolve_import("pkg/main.py", "..sibling", paths) == "sibling.py"
    assert resolve_import("web/ui/main.tsx", "../x", paths) == "web/x.ts"
    assert resolve_import("web/main.js", "./ui", paths) == "web/ui/index.tsx"
    assert resolve_import("web/main.js", "package", paths) is None
    assert resolve_import("main.go", "./x", paths) is None


def test_resolve_absolute_python_imports():
    paths = {
        "maths.py",
        "src/contextprune/store.py",
        "src/contextprune/__init__.py",
        "apps/one/shared.py",
        "apps/two/shared.py",
        "apps/two/deep/shared.py",
    }
    assert resolve_import("main.py", "maths", paths) == "maths.py"
    assert resolve_import("src/contextprune/cli.py", "contextprune.store", paths) == (
        "src/contextprune/store.py"
    )
    assert resolve_import("src/main.py", "contextprune", paths) == ("src/contextprune/__init__.py")
    assert resolve_import("apps/two/main.py", "shared", paths) == "apps/two/shared.py"
    assert resolve_import("main.py", "unknown", paths) is None
    assert resolve_import("apps/two/main.py", "maths", paths) == "maths.py"
