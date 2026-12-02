"""The Streamlit file should stay a thin wrapper around ``spiral.py``."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SPIRAL_IMPORTS = {
    "CHART_HEIGHT",
    "CHART_WIDTH",
    "DEFAULT_POINTS",
    "DEFAULT_TURNS",
    "MAX_POINTS",
    "MAX_TURNS",
    "MIN_POINTS",
    "MIN_TURNS",
    "POINT_COLOR",
    "POINT_OPACITY",
    "spiral_points",
}


def test_app_imports_the_shared_spiral_contract():
    tree = ast.parse((ROOT / "streamlit_app.py").read_text(encoding="utf-8"))
    imported = set()
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == "spiral":
            imported.update(alias.name for alias in node.names)
    assert imported == SPIRAL_IMPORTS


def test_app_does_not_reimplement_the_geometry():
    source = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported_modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported_modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_modules.add(node.module.split(".")[0])
    assert "math" not in imported_modules
    assert "spiral_points(" in source
    assert "Number of points in spiral" in source
    assert "Number of turns in spiral" in source


def test_geometry_module_does_not_import_the_ui_stack():
    tree = ast.parse((ROOT / "spiral.py").read_text(encoding="utf-8"))
    imported_modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported_modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_modules.add(node.module.split(".")[0])
    assert imported_modules.isdisjoint({"streamlit", "altair", "pandas"})
