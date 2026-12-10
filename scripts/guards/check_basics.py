"""基础规则：CHECK 约束、TS enum。

对应规范：[数据库规范](../docs/规范/数据库规范.md) §2/§3.1、
[工程规范](../docs/规范/工程规范.md) §2。
规则 ID：BASIC-001（CHECK 约束）、BASIC-002（TS enum）。
"""

from __future__ import annotations

import re
from pathlib import Path

from _common import Violation, is_allowed, iter_files, parse_allows, read_text

CHECK_RE = re.compile(r"\bCheckConstraint\b|check_constraint\s*=")
TS_ENUM_RE = re.compile(r"(?m)^\s*(?:export\s+)?(?:const\s+)?enum\s+[A-Za-z_$]")


def check_check_constraint(roots: list[Path]) -> list[Violation]:
    violations: list[Violation] = []
    for root in roots:
        for path in iter_files(root, {".py"}):
            text = read_text(path)
            allows = parse_allows(text)
            for i, line in enumerate(text.splitlines(), start=1):
                if not CHECK_RE.search(line):
                    continue
                violation = Violation(
                    "BASIC-001",
                    path,
                    i,
                    "使用 CHECK 约束（禁用，值域校验收敛在应用层）",
                )
                if is_allowed(violation.rule, i, allows):
                    continue
                violations.append(violation)
    return violations


def check_ts_enum(web_src: Path) -> list[Violation]:
    violations: list[Violation] = []
    for path in iter_files(web_src, {".ts", ".tsx"}):
        text = read_text(path)
        allows = parse_allows(text)
        for i, line in enumerate(text.splitlines(), start=1):
            if not TS_ENUM_RE.search(line):
                continue
            violation = Violation(
                "BASIC-002",
                path,
                i,
                "使用 TS enum，须改为 as const + 联合类型（工程规范 §2）",
            )
            if is_allowed(violation.rule, i, allows):
                continue
            violations.append(violation)
    return violations


def run(api_app: Path, migrations: Path, web_src: Path) -> tuple[list[Violation], list[str]]:
    violations: list[Violation] = []
    violations += check_check_constraint([api_app, migrations])
    violations += check_ts_enum(web_src)
    return violations, []
