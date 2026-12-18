"""前后端错误码同步：Python 注册表与 TS 文案表必须一一对应。

对应规范：[后端规范](../docs/规范/后端规范.md) §9。
规则 ID：
- SYNC-001：`core/error_codes.py` 的码与 `packages/shared/src/statusText.ts`
  的 `CODE_TEXT` 键双向比对，任一侧缺登记即报错。
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from _common import Violation, read_text

TS_KEY_RE = re.compile(r"^\s*(\d+)\s*:", re.M)


def _python_codes(path: Path) -> dict[int, int]:
    """错误码 → 定义行号（只取模块级 `NAME = 整数` 常量）。"""
    codes: dict[int, int] = {}
    tree = ast.parse(read_text(path), filename=str(path))
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name) or not isinstance(node.value, ast.Constant):
            continue
        value = node.value.value
        if isinstance(value, int) and not isinstance(value, bool):
            codes.setdefault(value, node.lineno)
    return codes


def _ts_codes(path: Path) -> dict[int, int]:
    """CODE_TEXT 的键 → 行号。"""
    codes: dict[int, int] = {}
    for lineno, line in enumerate(read_text(path).splitlines(), start=1):
        match = TS_KEY_RE.match(line)
        if match:
            codes.setdefault(int(match.group(1)), lineno)
    return codes


def run(api_app: Path, shared_src: Path) -> tuple[list[Violation], list[str]]:
    """双向比对错误码注册表，返回 (违规, 豁免)。"""
    py_path = api_app / "core" / "http" / "error_codes.py"
    ts_path = shared_src / "statusText.ts"
    if not py_path.is_file() or not ts_path.is_file():
        return [], []

    python_codes = _python_codes(py_path)
    ts_codes = _ts_codes(ts_path)
    violations: list[Violation] = []
    for code, line in python_codes.items():
        if code not in ts_codes:
            violations.append(
                Violation("SYNC-001", py_path, line, f"错误码 {code} 未在 CODE_TEXT 登记文案")
            )
    for code, line in ts_codes.items():
        if code not in python_codes:
            violations.append(
                Violation(
                    "SYNC-001",
                    ts_path,
                    line,
                    f"CODE_TEXT 键 {code} 未在 error_codes.py 注册",
                )
            )
    return violations, []
