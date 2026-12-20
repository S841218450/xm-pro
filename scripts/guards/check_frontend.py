"""前端规则：轮询实现方式（对应前端规范 §5.1）与组件文件行数（§2.1）。

规则 ID：
- FE-001：禁止手写 setInterval/setTimeout 自制轮询（统一走 useRequest 的 pollingInterval）
- FE-002：禁止轮询间隔写死数字字面量（应走阶梯退避 + 抖动，避免固定间隔打满）
- FE-004：前端组件 .tsx > 500 行必须拆分（>400 行预警）
"""

from __future__ import annotations

import re
from pathlib import Path

from _common import (
    LEVEL_ERROR,
    LEVEL_WARN,
    Violation,
    header_allows,
    iter_files,
    parse_allows,
    read_text,
)

SET_TIMER_RE = re.compile(r"\b(setInterval|setTimeout)\s*\(")
RAW_FETCH_RE = re.compile(r"(?<![\w.])fetch\s*\(|new\s+XMLHttpRequest\s*\(")
REQUEST_ENTRY = Path("lib") / "request.ts"
FIXED_INTERVAL_RE = re.compile(r"pollingInterval\s*:\s*\d{2,}")
ALLOW_RE_HINT = "# guard: allow-{rule}"

COMPONENT_WARN_LINES = 400
COMPONENT_HARD_LINES = 500

# 这些文件里出现 setTimeout 是合理用途（防抖、动画收尾、延迟关闭），
# 但"轮询"必须走 useRequest；这里只拦 setInterval，并对其余 setTimeout 给提示级。
POLL_HINT = "轮询请用 useRequest 的 pollingInterval / pollingWhenHidden"


def check_no_manual_timer(web_src: Path) -> list[Violation]:
    """FE-001：setInterval 一律拦；setTimeout 仅提示（多数是合理的单次延迟）。"""
    violations: list[Violation] = []
    for path in iter_files(web_src, {".ts", ".tsx"}):
        if ".test." in path.name or ".spec." in path.name:
            continue
        # lib/request.ts 的 setTimeout 是"请求超时"，不是自制轮询，规则不适用
        if path.name == "request.ts" and path.parent.name == "lib":
            continue
        text = read_text(path)
        allows = parse_allows(text)
        for i, line in enumerate(text.splitlines(), start=1):
            match = SET_TIMER_RE.search(line)
            if not match:
                continue
            is_interval = match.group(1) == "setInterval"
            rule = "FE-001"
            if rule in allows.get(i, set()) or rule in allows.get(i - 1, set()):
                continue
            violations.append(
                Violation(
                    rule,
                    path,
                    i,
                    f"手写 {match.group(1)}；{POLL_HINT}（前端规范 §5.1）",
                    LEVEL_ERROR if is_interval else LEVEL_WARN,
                )
            )
    return violations


def check_no_fixed_polling(web_src: Path) -> list[Violation]:
    """FE-002：pollingInterval 不能写死数字（要阶梯 + 抖动）。"""
    violations: list[Violation] = []
    for path in iter_files(web_src, {".ts", ".tsx"}):
        text = read_text(path)
        allows = parse_allows(text)
        for i, line in enumerate(text.splitlines(), start=1):
            if not FIXED_INTERVAL_RE.search(line):
                continue
            if "FE-002" in allows.get(i, set()) or "FE-002" in allows.get(i - 1, set()):
                continue
            violations.append(
                Violation(
                    "FE-002",
                    path,
                    i,
                    "轮询间隔写死数字；应阶梯退避（3/5/8/13/20s）+ 抖动（前端规范 §5.1）",
                )
            )
    return violations


def check_request_entry(web_src: Path) -> list[Violation]:
    """FE-003：请求只经 lib/request.ts，业务代码不得直接 fetch/XHR。"""
    violations: list[Violation] = []
    for path in iter_files(web_src, {".ts", ".tsx"}):
        if path.name in {"request.ts"} and path.parent.name == "lib":
            continue  # 唯一允许的请求入口
        if ".test." in path.name or ".spec." in path.name:
            continue
        text = read_text(path)
        allows = parse_allows(text)
        for i, line in enumerate(text.splitlines(), start=1):
            if not RAW_FETCH_RE.search(line):
                continue
            if "FE-003" in allows.get(i, set()) or "FE-003" in allows.get(i - 1, set()):
                continue
            violations.append(
                Violation(
                    "FE-003",
                    path,
                    i,
                    "直接调用 fetch/XHR；请求只经 @/lib/request（前端规范 §4）",
                )
            )
    return violations


def check_component_file_sizes(web_src: Path) -> list[Violation]:
    """FE-004：组件 .tsx > 500 行必须拆（error），> 400 行预警；文件头 10 行可整文件豁免。"""
    violations: list[Violation] = []
    for path in iter_files(web_src, {".tsx"}):
        text = read_text(path)
        if "FE-004" in header_allows(text):
            continue
        count = len(text.splitlines())
        if count > COMPONENT_HARD_LINES:
            violations.append(
                Violation(
                    "FE-004",
                    path,
                    1,
                    f"组件 {count} 行，超过硬线 {COMPONENT_HARD_LINES} 行，必须拆分"
                    "（前端规范 §2.1）",
                )
            )
        elif count > COMPONENT_WARN_LINES:
            violations.append(
                Violation(
                    "FE-004",
                    path,
                    1,
                    f"组件 {count} 行，超过预警线 {COMPONENT_WARN_LINES} 行，请规划拆分"
                    "（前端规范 §2.1）",
                    LEVEL_WARN,
                )
            )
    return violations


def run(web_src: Path) -> tuple[list[Violation], list[str]]:
    violations: list[Violation] = []
    violations += check_no_manual_timer(web_src)
    violations += check_no_fixed_polling(web_src)
    violations += check_request_entry(web_src)
    violations += check_component_file_sizes(web_src)
    return violations, []
