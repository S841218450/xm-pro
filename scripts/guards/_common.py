"""守门脚本共享工具：文件遍历、违规模型、豁免解析。

设计约定：
- 每个扫描器只做静态分析（AST/正则），不连库、不跑服务，保证 CI 与本地一致；
- 违规带**规则 ID**（如 `DB-001`），与规范文档 §9 的规则表一一对应，可追溯；
- 豁免写在违规行或其上一行：`# guard: allow-<规则ID> <理由>`；文件头 10 行内写
  `# guard: allow-<规则ID>` 可豁免整文件（用于行数阈值这类整文件级规则）。
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

SKIP_DIRS = {
    ".git",
    ".venv",
    ".temp",
    "__pycache__",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
    "node_modules",
    "dist",
    "build",
}

PY_SUFFIXES = {".py"}
FE_SUFFIXES = {".ts", ".tsx"}
SOURCE_SUFFIXES = PY_SUFFIXES | FE_SUFFIXES

ALLOW_RE = re.compile(r"#\s*guard:\s*allow-([A-Z]+-\d{3})\b")
HEADER_ALLOW_LINES = 10

LEVEL_ERROR = "error"
LEVEL_WARN = "warn"


@dataclass(frozen=True)
class Violation:
    """一条违规：规则 ID + 位置 + 说明 + 级别。"""

    rule: str
    path: Path
    line: int
    message: str
    level: str = LEVEL_ERROR

    def render(self, root: Path) -> str:
        try:
            rel = self.path.relative_to(root)
        except ValueError:
            rel = self.path
        flag = "" if self.level == LEVEL_ERROR else " [warn]"
        return f"{rel}:{self.line} {self.rule}{flag} {self.message}"


def iter_files(root: Path, suffixes: set[str]):
    """遍历 root 下的源码文件，跳过依赖/缓存目录。"""
    if not root.exists():
        return
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix in suffixes:
            yield path


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def line_count(path: Path) -> int:
    return len(read_text(path).splitlines())


def parse_allows(text: str) -> dict[int, set[str]]:
    """解析行级豁免：行号 → 允许的规则集合（作用于该行本身与下一行）。"""
    allows: dict[int, set[str]] = {}
    for i, line in enumerate(text.splitlines(), start=1):
        for m in ALLOW_RE.finditer(line):
            allows.setdefault(i, set()).add(m.group(1))
    return allows


def header_allows(text: str) -> set[str]:
    """文件头豁免：只读前 10 行，用于整文件级规则（行数阈值）。"""
    allowed: set[str] = set()
    for line in text.splitlines()[:HEADER_ALLOW_LINES]:
        for m in ALLOW_RE.finditer(line):
            allowed.add(m.group(1))
    return allowed


def is_allowed(rule: str, line: int, allows: dict[int, set[str]]) -> bool:
    return rule in allows.get(line, set()) or rule in allows.get(line - 1, set())


def parse_ast(path: Path) -> ast.Module | None:
    """解析 Python 文件为 AST；语法错误返回 None（交给 ruff/mypy 报）。"""
    try:
        return ast.parse(read_text(path), filename=str(path))
    except SyntaxError:
        return None


def unparse(node: ast.AST | None) -> str:
    if node is None:
        return ""
    try:
        return ast.unparse(node)
    except Exception:  # pragma: no cover - ast.unparse 对合法节点不会失败
        return ""


def call_name(node: ast.Call) -> str:
    """取调用名：`DateTime(...)` → DateTime；`sa.DateTime(...)` → DateTime。"""
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def keyword_is_true(node: ast.Call, name: str) -> bool:
    for kw in node.keywords:
        if kw.arg == name and isinstance(kw.value, ast.Constant):
            return bool(kw.value.value)
    return False


def has_keyword(node: ast.Call, name: str) -> bool:
    return any(kw.arg == name for kw in node.keywords)


def collects(exemptions: list[str], violation: Violation, allows: dict[int, set[str]]) -> bool:
    """统一豁免判定：命中则记录到 exemptions 并跳过。"""
    if is_allowed(violation.rule, violation.line, allows):
        exemptions.append(f"{violation.rule} {violation.path}:{violation.line}")
        return True
    return False
