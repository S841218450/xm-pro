#!/usr/bin/env python3
"""约定守门脚本：一次跑完所有静态约束扫描，用退出码给结论。

规则来源（每条规则 ID 都能在规范里查到）：
- LAYOUT-*：docs/规范/后端规范.md §4/§9（文件行数、目录收集、分层方向）
- API-*：docs/规范/接口规范.md §8/§9（信封、分页、返回体、分层泄漏、错误码）
- DB-*：docs/规范/数据库规范.md §9（外键索引、时区、浮点、无界查询、拼 SQL）
- BASIC-*：数据库规范 CHECK 约束、工程规范 TS enum
- FE-*：前端规范 §5.1 轮询约束（手写定时器 / 写死间隔）
- COMMENT-*：工程规范 §8（docstring 行数 / 字段备注 / 变更日期注记）
- DOC-*：工程规范 §7（文档业务流程图）
- SYNC-*：后端规范 §9（前后端错误码同步）

用法：
    python3 scripts/guards/check_conventions.py            # error 判失败，warn 只提示
    python3 scripts/guards/check_conventions.py --strict   # warn 也判失败
    python3 scripts/guards/check_conventions.py --list     # 只列规则清单

退出码：0 通过 / 1 存在违规 / 2 前置缺失。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_api_contract  # noqa: E402
import check_backend_layout  # noqa: E402
import check_basics  # noqa: E402
import check_comments  # noqa: E402
import check_db_schema  # noqa: E402
import check_docs  # noqa: E402
import check_frontend  # noqa: E402
import check_sync  # noqa: E402
from _common import LEVEL_ERROR, LEVEL_WARN, Violation  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
API_ROOT = REPO_ROOT / "orchard" / "apps" / "api"
API_APP = API_ROOT / "app"
API_MIGRATIONS = API_ROOT / "migrations"
WEB_SRC = REPO_ROOT / "orchard" / "apps" / "orchard-admin-web" / "src"
SHARED_SRC = REPO_ROOT / "packages" / "shared" / "src"

RULES: dict[str, str] = {
    "LAYOUT-001": "任意源码 > 1500 行",
    "LAYOUT-002": "任意源码 > 600 行（warn）",
    "LAYOUT-003": "模块层文件超上限（service/repo/router 200，schemas/models 400）",
    "LAYOUT-004": "repo 依赖 schemas",
    "LAYOUT-005": "core 依赖 modules",
    "LAYOUT-006": "模块根平铺 *_service.py 等",
    "LAYOUT-007": "service.py 与 service/ 并存",
    "LAYOUT-008": "模块根 .py 文件过多（warn）",
    "API-001": "路由缺 response_model=Envelope[...]",
    "API-002": "list_* 路由未返回 PageData",
    "API-003": "列表返回体嵌套集合",
    "API-004": "service/repo/models 引入 fastapi",
    "API-005": "router 引入 sqlalchemy",
    "API-006": "XxxIn 含服务端字段",
    "API-007": "BizError 魔法数字",
    "DB-001": "外键列缺索引",
    "DB-002": "DateTime 缺 timezone=True",
    "DB-003": "使用 Float/REAL",
    "DB-004": "表名非 snake_case 或疑似复数（warn）",
    "DB-005": "list_* 查询缺 limit()",
    "DB-006": "SELECT *",
    "DB-007": "f-string/format 拼 SQL",
    "DB-008": "order_by 使用无索引列（warn）",
    "DB-009": "for 循环内逐条 session 查询（N+1）",
    "BASIC-001": "CHECK 约束",
    "BASIC-002": "TS enum",
    "FE-001": "手写 setInterval/setTimeout 轮询",
    "FE-002": "轮询间隔写死数字",
    "FE-003": "业务代码直接 fetch/XHR",
    "FE-004": "前端组件 .tsx > 500 行（>400 warn）",
    "COMMENT-001": "函数/类 docstring 超过 3 行",
    "COMMENT-002": "字段 JSDoc 超过 1 行",
    "COMMENT-003": "注释含变更日期注记（历史只进 docs/decisions）",
    "DOC-001": "涉及业务流程的文档缺流程执行图（mermaid/文本流程图）",
    "SYNC-001": "前后端错误码不一致（error_codes.py 与 CODE_TEXT）",
}


def collect() -> tuple[list[Violation], list[str]]:
    violations: list[Violation] = []
    exemptions: list[str] = []
    for runner in (
        lambda: check_backend_layout.run(API_APP, REPO_ROOT),
        lambda: check_api_contract.run(API_APP),
        lambda: check_db_schema.run(API_APP),
        lambda: check_basics.run(API_APP, API_MIGRATIONS, WEB_SRC),
        lambda: check_frontend.run(WEB_SRC),
        lambda: check_comments.run(API_APP, WEB_SRC),
        lambda: check_docs.run(REPO_ROOT / "docs", REPO_ROOT / "orchard" / "docs"),
        lambda: check_sync.run(API_APP, SHARED_SRC),
    ):
        found, exempted = runner()
        violations += found
        exemptions += exempted
    return violations, exemptions


def main(argv: list[str]) -> int:
    if "--list" in argv:
        for rule, desc in sorted(RULES.items()):
            print(f"{rule}  {desc}")
        return 0

    strict = "--strict" in argv

    missing = [str(p) for p in (API_APP, API_MIGRATIONS, WEB_SRC) if not p.exists()]
    if missing:
        print("前置缺失（退出码 2）：以下目录不存在", file=sys.stderr)
        for path in missing:
            print(f"  - {path}", file=sys.stderr)
        return 2

    violations, exemptions = collect()
    errors = [v for v in violations if v.level == LEVEL_ERROR]
    warns = [v for v in violations if v.level == LEVEL_WARN]

    if violations:
        print(f"约定守门：{len(errors)} 处违规，{len(warns)} 处预警")
        for v in sorted(violations, key=lambda x: (x.rule, str(x.path), x.line)):
            print(f"  - {v.render(REPO_ROOT)}")
    if exemptions:
        print(f"豁免（{len(exemptions)}，可审计）：")
        for item in exemptions:
            print(f"  ~ {item}")

    if errors or (strict and warns):
        return 1
    if not violations:
        print("约定守门：通过（0 违规）")
    else:
        print(f"约定守门：通过（{len(warns)} 处预警，未阻塞；--strict 会判失败）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
