"""文档规则：涉及业务流程的文档必须内嵌流程执行图。

对应规范：[工程规范](../../docs/规范/工程规范.md) §7。
规则 ID：DOC-001。

判定口径：
- 触发：文档存在含「流程 / 闭环 / 链路 / 时序」的标题（# ~ ####），
  即视为"郑重其事地开了一节讲流程"；
- 满足：文档内含至少一个流程执行图——mermaid（flowchart / sequenceDiagram /
  graph / stateDiagram）或 ```text 文本流程图（含 → ↓ ├ └ 连接符中至少两种）；
- 豁免：文档头 10 行内写 `<!-- guard: allow-DOC-001 理由 -->`（整文件豁免，
  兼容 `# guard: allow-DOC-001` 形式）。

只做静态分析，不连库、不跑服务。
"""

from __future__ import annotations

import re
from pathlib import Path

from _common import Violation, iter_files, read_text

FLOW_HEADING_RE = re.compile(r"^#{1,4}\s+.*(流程|闭环|链路|时序)")
FENCE_RE = re.compile(r"^```(\S*)\s*$")
MERMAID_FLOW_RE = re.compile(
    r"flowchart|sequenceDiagram|^\s*(?:graph|stateDiagram)\b", re.MULTILINE
)
FLOW_ARROW_CHARS = "→↓├└"
FILE_EXEMPT_RE = re.compile(r"guard:\s*allow-DOC-001\b")


def _fenced_spans(text: str) -> tuple[list[tuple[str, str]], set[int]]:
    """解析 ``` 围栏：返回 [(语言, 内容)] 与处于围栏内的行号集合（忽略未闭合围栏）。"""
    blocks: list[tuple[str, str]] = []
    inside_lines: set[int] = set()
    lang: str | None = None
    start = 0
    lines: list[str] = []
    for i, line in enumerate(text.splitlines(), start=1):
        m = FENCE_RE.match(line)
        if m:
            if lang is None:
                lang, start, lines = m.group(1), i, []
            else:
                blocks.append((lang, "\n".join(lines)))
                inside_lines.update(range(start + 1, i))
                lang, lines = None, []
            continue
        if lang is not None:
            lines.append(line)
    return blocks, inside_lines


def _has_flow_diagram(blocks: list[tuple[str, str]]) -> bool:
    for lang, content in blocks:
        if lang == "mermaid" and MERMAID_FLOW_RE.search(content):
            return True
        if lang in ("", "text") and len({ch for ch in FLOW_ARROW_CHARS if ch in content}) >= 2:
            return True
    return False


def check_doc_flow_diagram(roots: list[Path]) -> list[Violation]:
    violations: list[Violation] = []
    for root in roots:
        for path in iter_files(root, {".md"}):
            text = read_text(path)
            if FILE_EXEMPT_RE.search("\n".join(text.splitlines()[:10])):
                continue
            blocks, inside = _fenced_spans(text)
            if _has_flow_diagram(blocks):
                continue
            heading_line = next(
                (
                    i
                    for i, line in enumerate(text.splitlines(), start=1)
                    if i not in inside and FLOW_HEADING_RE.match(line)
                ),
                None,
            )
            if heading_line is not None:
                violations.append(
                    Violation(
                        "DOC-001",
                        path,
                        heading_line,
                        "涉及业务流程的文档缺流程执行图（mermaid 或文本流程图；工程规范 §7）",
                    )
                )
    return violations


def run(docs_root: Path, orchard_docs_root: Path) -> tuple[list[Violation], list[str]]:
    return check_doc_flow_diagram([docs_root, orchard_docs_root]), []
