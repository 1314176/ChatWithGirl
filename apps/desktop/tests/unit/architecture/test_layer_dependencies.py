# -*- coding: utf-8 -*-
# @Time: 2026/08/17 23:45
# @Author: MrWu
# @File: test_layer_dependencies.py
# @Software: Codex


import ast
from collections.abc import Iterator
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[5]
_API_PACKAGE_ROOT = _PROJECT_ROOT / "services" / "api" / "src" / "chatwithgirl_api"
_DESKTOP_PACKAGE_ROOT = _PROJECT_ROOT / "apps" / "desktop" / "src" / "chatwithgirl_desktop"
_LAYER_ROOTS = {
    "desktop_presentation": _DESKTOP_PACKAGE_ROOT / "presentation",
    "api_presentation": _API_PACKAGE_ROOT / "presentation",
    "application": _API_PACKAGE_ROOT / "application",
    "domain": _API_PACKAGE_ROOT / "domain",
    "infrastructure": _API_PACKAGE_ROOT / "infrastructure",
}
_FORBIDDEN_IMPORTS = {
    "desktop_presentation": ("chatwithgirl_api",),
    "api_presentation": (
        "chatwithgirl_api.domain",
        "chatwithgirl_api.infrastructure",
        "chatwithgirl_desktop",
    ),
    "application": (
        "chatwithgirl_api.infrastructure",
        "chatwithgirl_api.presentation",
        "chatwithgirl_desktop",
    ),
    "domain": (
        "chatwithgirl_api.application",
        "chatwithgirl_api.infrastructure",
        "chatwithgirl_desktop",
        "PySide6",
        "httpx",
        "sqlalchemy",
    ),
    "infrastructure": ("chatwithgirl_api.presentation", "chatwithgirl_desktop"),
}


# 遍历指定分层目录内的 Python 源文件。
def _iter_python_files(layer_name: str) -> Iterator[Path]:
    yield from _LAYER_ROOTS[layer_name].rglob("*.py")


# 提取 Python 文件声明的全部导入模块名。
def _collect_imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imports.add(node.module)
    return imports


# 验证规划文档定义的四个主要分层包均真实存在。
def test_primary_layer_packages_exist() -> None:
    missing_layers = [
        str(path.relative_to(_PROJECT_ROOT)) for path in _LAYER_ROOTS.values() if not path.is_dir()
    ]

    assert missing_layers == []


# 验证各分层不会导入依赖方向之外的模块。
def test_layer_imports_follow_clean_architecture() -> None:
    violations: list[str] = []
    for layer_name, forbidden_prefixes in _FORBIDDEN_IMPORTS.items():
        for path in _iter_python_files(layer_name):
            for imported_module in _collect_imports(path):
                if imported_module.startswith(forbidden_prefixes):
                    relative_path = path.relative_to(_PROJECT_ROOT)
                    violations.append(f"{relative_path}: {imported_module}")

    assert violations == []
