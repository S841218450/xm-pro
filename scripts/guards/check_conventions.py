#!/usr/bin/env python3
"""约定守门脚本：扫描仓库内违反规范硬性红线的代码。

规则来源：
- BizError 错误码必须用 core/error_codes.py 常量（接口规范 §错误码）
- 路由必须标 response_model=Envelope[...]（接口规范 §1/§2，/api/health 豁免）
- 数据库禁用 CHECK 约束（数据库规范 §2/§3.1，值域校验收敛应用层）
- TS 禁用 enum（工程规范 §2，用 as const）

退出码：0 无违规 / 1 存在违规 / 2 前置缺失。
"""

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
API_APP = REPO_ROOT / "orchard" / "apps" / "api" / "app"
API_MIGRATIONS = REPO_ROOT / "orchard" / "apps" / "api" / "migrations"
WEB_SRC = REPO_ROOT / "orchard" / "apps" / "orchard-admin-web" / "src"

SKIP_DIRS = {
    ".git",
    ".venv",
    ".temp",
    "__pycache__",
    ".mypy_cache",
    "node_modules",
    "dist",
}

# BizError(1001, ...) 或 BizError(code=1001, ...) —— 魔法数字
BIZERROR_MAGIC_RE = re.compile(r"BizError\(\s*(?:code\s*=\s*)?(\d{3,4})\b")

# @router.get/post/put/patch/delete( 装饰器起始
ROUTER_DECOR_RE = re.compile(r"@router\.(get|post|put|patch|delete)\s*\(")
# 装饰器块内出现 def 视为装饰器参数区结束
DEF_RE = re.compile(r"^\s*(?:async\s+)?def\s")

# TS enum：enum Foo { / export enum Foo {
TS_ENUM_RE = re.compile(r"(?m)^\s*(?:export\s+)?enum\s+[A-Za-z_$]")


def iter_files(root: Path, suffixes: set[str]):
    if not root.exists():
        return
    for path in root.rglob("*"):
        if path.is_dir():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix in suffixes:
            yield path


def check_bizerror_magic() -> list[str]:
    violations = []
    for path in iter_files(API_APP, {".py"}):
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            m = BIZERROR_MAGIC_RE.search(line)
            if m:
                violations.append(
                    f"{path.relative_to(REPO_ROOT)}:{i} "
                    f"BizError 使用魔法数字 {m.group(1)}，须改用 core/error_codes.py 常量"
                )
    return violations


def check_router_envelope() -> list[str]:
    violations = []
    if not API_APP.exists():
        return violations
    for router_file in sorted(API_APP.glob("modules/*/router.py")):
        lines = router_file.read_text(encoding="utf-8").splitlines()
        i = 0
        while i < len(lines):
            if ROUTER_DECOR_RE.search(lines[i]):
                start = i + 1
                # 收集装饰器块：含装饰器行本身（参数可能多行），直到 def 行为止
                j = i + 1
                block: list[str] = [lines[i]]
                while j < len(lines) and not DEF_RE.match(lines[j]):
                    block.append(lines[j])
                    j += 1
                if not any("response_model=Envelope[" in b for b in block):
                    rel = router_file.relative_to(REPO_ROOT)
                    violations.append(
                        f"{rel}:{start} @router 路由缺少 response_model=Envelope[...] 标注"
                    )
                i = j
            else:
                i += 1
    return violations


def check_check_constraint() -> list[str]:
    violations = []
    for root in (API_APP, API_MIGRATIONS):
        for path in iter_files(root, {".py"}):
            for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                if re.search(r"\bCheckConstraint\b|check_constraint\s*=", line):
                    violations.append(
                        f"{path.relative_to(REPO_ROOT)}:{i} "
                        "使用 CHECK 约束（数据库规范禁用，值域校验收敛在应用层）"
                    )
    return violations


def check_ts_enum() -> list[str]:
    violations = []
    for path in iter_files(WEB_SRC, {".ts", ".tsx"}):
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if TS_ENUM_RE.search(line):
                violations.append(
                    f"{path.relative_to(REPO_ROOT)}:{i} 使用 TS enum，须改为 as const + 联合类型"
                )
    return violations


def main() -> int:
    missing = [
        str(p)
        for p, cond in [
            (API_APP, API_APP.exists()),
            (API_MIGRATIONS, API_MIGRATIONS.exists()),
            (WEB_SRC, WEB_SRC.exists()),
        ]
        if not cond
    ]
    if missing:
        print("前置缺失（退出码 2）：目录不存在", file=sys.stderr)
        for p in missing:
            print(f"  - {p}", file=sys.stderr)
        return 2

    violations = (
        check_bizerror_magic()
        + check_router_envelope()
        + check_check_constraint()
        + check_ts_enum()
    )

    if violations:
        print(f"约定守门：{len(violations)} 处违规")
        for v in violations:
            print(f"  - {v}")
        return 1

    print("约定守门：通过（0 违规）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
