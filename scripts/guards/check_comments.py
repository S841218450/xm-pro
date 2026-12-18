"""注释规则：docstring 行数、字段备注行数、变更日期注记。

对应规范：[工程规范](../docs/规范/工程规范.md) §8。
规则 ID：
- COMMENT-001：函数/方法/类 docstring 超过 3 行（模块头豁免）；
- COMMENT-002：TS 字段 JSDoc 超过 1 行；
- COMMENT-003：注释含变更日志式日期（日期 + 变更动词/版本注记），
  决策引用、`docs/` 路径与实测事实除外。
"""

from __future__ import annotations

import io
import re
import tokenize
from pathlib import Path

from _common import Violation, iter_files, parse_ast, read_text

DOC_MAX_LINES = 3
FIELD_DOC_MAX_LINES = 1

DATE_RE = re.compile(r"20\d{2}[-/年]\d{1,2}(?:[-/月]\d{1,2}日?)?")
CHANGE_WORD_RE = re.compile(
    r"新增|修改|变更|调整|补充|移除|删除|简化|重构|优化|上线|改造|升级|迁移|拆分|合并"
    r"|简化版|旧版|新版|初版|终版|版本"
)
ALLOW_HINT_RE = re.compile(r"决策|docs/")
ALLOW_RE = re.compile(r"(?://|#)\s*guard:\s*allow-([A-Z]+-\d{3})\b")

JSDOC_RE = re.compile(r"/\*\*(.*?)\*/", re.S)
FIELD_LINE_RE = re.compile(r"^\s*(?:readonly\s+)?[A-Za-z_$][\w$]*\??\s*:")
FUNC_LINE_RE = re.compile(
    r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function|class|interface)\b"
    r"|^\s*(?:export\s+)?(?:const|let)\s+[A-Za-z_$][\w$]*\s*(?::[^=]+)?=\s*"
    r"(?:async\s*)?(?:function\b|\()"
)


def _content_lines(text: str) -> list[str]:
    """去掉空行与 JSDoc 前导 `*`，返回有内容的行。"""
    lines = []
    for raw in text.splitlines():
        line = raw.strip().lstrip("*").strip()
        if line:
            lines.append(line)
    return lines


def _line_allows(text: str) -> dict[int, set[str]]:
    """行级豁免（Python 用 `#`，TS 用 `//`）：行号 → 规则集合。"""
    allows: dict[int, set[str]] = {}
    for i, line in enumerate(text.splitlines(), start=1):
        for match in ALLOW_RE.finditer(line):
            allows.setdefault(i, set()).add(match.group(1))
    return allows


def _allowed(rule: str, line: int, allows: dict[int, set[str]]) -> bool:
    return rule in allows.get(line, set()) or rule in allows.get(line - 1, set())


def _change_note(message: str) -> bool:
    """判断一行注释是否为变更日期注记。"""
    for match in DATE_RE.finditer(message):
        prefix = message[: match.start()]
        if ALLOW_HINT_RE.search(prefix):
            continue
        if CHANGE_WORD_RE.search(message):
            return True
    return False


def check_py_docstrings(api_app: Path) -> list[Violation]:
    """COMMENT-001：函数/方法/类 docstring ≤3 行（模块头豁免）。"""
    violations: list[Violation] = []
    for path in iter_files(api_app, {".py"}):
        tree = parse_ast(path)
        if tree is None:
            continue
        allows = _line_allows(read_text(path))
        for node in _py_doc_nodes(tree):
            doc = _py_docstring(node)
            if doc is None:
                continue
            lines = _content_lines(doc)
            if len(lines) <= DOC_MAX_LINES:
                continue
            line = node.body[0].lineno
            violation = Violation(
                "COMMENT-001",
                path,
                line,
                f"函数/类 docstring {len(lines)} 行（上限 3）；细节外链规范或决策",
            )
            if _allowed(violation.rule, line, allows):
                continue
            violations.append(violation)
    return violations


def _py_doc_nodes(tree):
    import ast

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield node


def _py_docstring(node) -> str | None:
    import ast

    doc = ast.get_docstring(node, clean=False)
    if not doc or not node.body:
        return None
    first = node.body[0]
    if not (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)):
        return None
    return doc if isinstance(first.value.value, str) else None


def check_ts_docs(web_src: Path) -> list[Violation]:
    """COMMENT-001/002：函数与类的 JSDoc ≤3 行，字段 JSDoc ≤1 行。"""
    violations: list[Violation] = []
    for path in iter_files(web_src, {".ts", ".tsx"}):
        text = read_text(path)
        allows = _line_allows(text)
        for match in JSDOC_RE.finditer(text):
            after = text[match.end() :].lstrip("\n")
            next_line = after.splitlines()[0] if after.splitlines() else ""
            count = len(_content_lines(match.group(1)))
            line = text[: match.start()].count("\n") + 1
            if FIELD_LINE_RE.match(next_line):
                if count <= FIELD_DOC_MAX_LINES:
                    continue
                violation = Violation(
                    "COMMENT-002",
                    path,
                    line,
                    f"字段 JSDoc {count} 行（上限 1）；只写业务含义",
                )
            elif FUNC_LINE_RE.match(next_line):
                if count <= DOC_MAX_LINES:
                    continue
                violation = Violation(
                    "COMMENT-001",
                    path,
                    line,
                    f"函数/类 JSDoc {count} 行（上限 3）；细节外链规范或决策",
                )
            else:
                continue
            if _allowed(violation.rule, line, allows):
                continue
            violations.append(violation)
    return violations


def check_change_notes(api_app: Path, web_src: Path) -> list[Violation]:
    """COMMENT-003：注释不得写变更日期，历史只进 docs/decisions。"""
    violations: list[Violation] = []
    for path in iter_files(api_app, {".py"}):
        text = read_text(path)
        allows = _line_allows(text)
        messages = list(_py_comment_lines(text)) + list(_py_docstring_lines(text))
        for i, message in messages:
            if not _change_note(message):
                continue
            violation = Violation(
                "COMMENT-003",
                path,
                i,
                "注释含变更日期注记；改为描述当前语义，变更记录只进 docs/decisions",
            )
            if _allowed(violation.rule, i, allows):
                continue
            violations.append(violation)

    for path in iter_files(web_src, {".ts", ".tsx"}):
        text = read_text(path)
        allows = _line_allows(text)
        for i, message in _ts_comment_lines(text):
            if not _change_note(message):
                continue
            violation = Violation(
                "COMMENT-003",
                path,
                i,
                "注释含变更日期注记；改为描述当前语义，变更记录只进 docs/decisions",
            )
            if _allowed(violation.rule, i, allows):
                continue
            violations.append(violation)
    return violations


def _py_comment_lines(text: str):
    """Python 注释行（tokenize 取 COMMENT，避开字符串里的 `#`）。"""
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT:
                yield token.start[0], token.string
    except (tokenize.TokenError, IndentationError):
        for i, line in enumerate(text.splitlines(), start=1):
            if "#" in line:
                yield i, line.split("#", 1)[1]


def _py_docstring_lines(text: str):
    """Python docstring 行（含模块头），行号按 docstring 起始行推算。"""
    import ast

    try:
        tree = ast.parse(text)
    except SyntaxError:
        return
    for node in ast.walk(tree):
        if not isinstance(
            node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        ):
            continue
        doc = ast.get_docstring(node, clean=False)
        if doc is None or not node.body:
            continue
        start = node.body[0].lineno
        for offset, line in enumerate(doc.splitlines()):
            yield start + offset, line


def _ts_comment_lines(text: str):
    """TS 注释：`//` 行注释与 `/* ... */` 块注释（含 `/**`）。"""
    for i, line in enumerate(text.splitlines(), start=1):
        marker = line.find("//")
        if marker >= 0:
            yield i, line[marker + 2 :]
    for match in re.finditer(r"/\*.*?\*/", text, re.S):
        start = text[: match.start()].count("\n") + 1
        for offset, line in enumerate(match.group(0).splitlines()):
            yield start + offset, line


def run(api_app: Path, web_src: Path) -> tuple[list[Violation], list[str]]:
    violations: list[Violation] = []
    violations += check_py_docstrings(api_app)
    violations += check_ts_docs(web_src)
    violations += check_change_notes(api_app, web_src)
    return violations, []
