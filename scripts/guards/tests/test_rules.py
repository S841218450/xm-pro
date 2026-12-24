#!/usr/bin/env python3
"""守门脚本自测：每条规则都必须「坏样本必报 / 好样本必过」。

目的：规范条款是可执行断言，不是文档口号。守门脚本自身退化（漏报/误报）时，
这里会先红，避免"规范看起来有守护、实际没守"。

运行：
    python3 scripts/guards/tests/test_rules.py
    python3 -m unittest discover -s scripts/guards/tests -p "test_*.py"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

GUARDS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(GUARDS_DIR))

import check_api_contract  # noqa: E402
import check_backend_layout  # noqa: E402
import check_comments  # noqa: E402
import check_db_schema  # noqa: E402
import check_docs  # noqa: E402
import check_frontend  # noqa: E402
from _common import LEVEL_WARN  # noqa: E402


def build_tree(root: Path, files: dict[str, str]) -> Path:
    """在临时目录里造一个最小 app 树，返回 **api app 目录**（root/app）。"""
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root / "app"


def rules_of(violations) -> list[str]:
    return [v.rule for v in violations]


def pad(lines: int, marker: str = "x = 1") -> str:
    return "\n".join([marker] * lines) + "\n"


MODEL_GOOD = '''
from sqlalchemy import DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdTimestampMixin


class Farm(Base, IdTimestampMixin):
    __tablename__ = "farm"
    name: Mapped[str] = mapped_column(String(64))
'''

ROUTER_GOOD = '''
from fastapi import APIRouter

from app.core.http.pagination import PageData
from app.core.http.response import Envelope, ok
from app.db.session import SessionDep

router = APIRouter(prefix="/admin/x")


@router.get("/things", response_model=Envelope[PageData[ThingOut]])
async def list_things(session: SessionDep) -> Envelope[PageData[ThingOut]]:
    return ok(None)
'''

SCHEMA_GOOD = '''
from pydantic import BaseModel


class ThingOut(BaseModel):
    id: str
    name: str


class ThingIn(BaseModel):
    name: str
'''


class LayoutRulesTest(unittest.TestCase):
    """LAYOUT-*：行数硬线、目录收集、分层方向。"""

    def test_big_file_blocks_over_1500(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_tree(root, {"app/modules/m/service.py": pad(1601)})
            found = check_backend_layout.check_file_sizes(root)
            self.assertIn("LAYOUT-001", rules_of(found))

    def test_small_file_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_tree(root, {"app/modules/m/service.py": pad(120)})
            self.assertEqual(check_backend_layout.check_file_sizes(root), [])

    def test_600_lines_warns_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_tree(root, {"app/modules/m/service.py": pad(700)})
            found = check_backend_layout.check_file_sizes(root)
            self.assertEqual(rules_of(found), ["LAYOUT-002"])
            self.assertEqual(found[0].level, LEVEL_WARN)

    def test_layer_file_over_limit_must_split(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = build_tree(Path(tmp), {"app/modules/m/service.py": pad(250)})
            self.assertIn("LAYOUT-003", rules_of(check_backend_layout.check_layer_file_sizes(app)))

    def test_layer_file_under_limit_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = build_tree(Path(tmp), {"app/modules/m/service.py": pad(150)})
            self.assertEqual(check_backend_layout.check_layer_file_sizes(app), [])

    def test_repo_must_not_import_schemas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = build_tree(
                Path(tmp),
                {"app/modules/m/repo.py": "from .schemas import FarmQuery\n"},
            )
            found = check_backend_layout.check_layer_import_direction(app)
            self.assertIn("LAYOUT-004", rules_of(found))

    def test_core_must_not_import_modules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = build_tree(
                Path(tmp),
                {"app/core/helper.py": "from app.modules.m import models\n"},
            )
            found = check_backend_layout.check_layer_import_direction(app)
            self.assertIn("LAYOUT-005", rules_of(found))

    def test_flat_resource_named_layer_file_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = build_tree(Path(tmp), {"app/modules/m/farm_service.py": "x = 1\n"})
            self.assertIn("LAYOUT-006", rules_of(check_backend_layout.check_flat_layer_naming(app)))

    def test_flat_and_dir_cannot_coexist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = build_tree(
                Path(tmp),
                {"app/modules/m/service.py": "x = 1\n", "app/modules/m/service/farm.py": "x = 1\n"},
            )
            self.assertIn("LAYOUT-007", rules_of(check_backend_layout.check_dir_conflicts(app)))

    def test_too_many_module_root_files_warns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            files = {f"app/modules/m/f{i}.py": "x = 1\n" for i in range(11)}
            app = build_tree(Path(tmp), files)
            found = check_backend_layout.check_module_root_files(app)
            self.assertEqual(rules_of(found), ["LAYOUT-008"])

    def test_tests_layout_requires_mirror_dirs(self) -> None:
        files = {"tests/core/test_a.py": "x = 1\n", "tests/modules/m/test_b.py": "x = 1\n"}
        with tempfile.TemporaryDirectory() as tmp:
            good = check_backend_layout.check_tests_layout(build_tree(Path(tmp), files))
            self.assertEqual(good, [])
            bad = build_tree(Path(tmp) / "bad", {"tests/test_x.py": "x = 1\n"})
            self.assertIn("LAYOUT-009", rules_of(check_backend_layout.check_tests_layout(bad)))


class ApiRulesTest(unittest.TestCase):
    """API-*：信封、分页、返回体、分层泄漏、入参字段、错误码。"""

    def _app(self, files: dict[str, str]) -> Path:
        tmp = tempfile.mkdtemp()
        return build_tree(Path(tmp), files)

    def test_missing_envelope(self) -> None:
        app = self._app(
            {
                "app/modules/m/router.py": 'from fastapi import APIRouter\n'
                "router = APIRouter()\n\n"
                '@router.get("/things")\nasync def list_things() -> dict:\n    return {}\n'
            }
        )
        self.assertIn("API-001", rules_of(check_api_contract.check_envelope(app)))

    def test_envelope_passes(self) -> None:
        app = self._app(
            {"app/modules/m/router.py": ROUTER_GOOD, "app/modules/m/schemas.py": SCHEMA_GOOD}
        )
        self.assertEqual(check_api_contract.check_envelope(app), [])

    def test_list_route_must_page(self) -> None:
        app = self._app(
            {
                "app/modules/m/router.py": 'from fastapi import APIRouter\n'
                "from app.core.http.response import Envelope\n"
                "router = APIRouter()\n\n"
                '@router.get("/things", response_model=Envelope[list[ThingOut]])\n'
                "async def list_things() -> Envelope[list[ThingOut]]:\n    return None\n"
            }
        )
        self.assertIn("API-002", rules_of(check_api_contract.check_list_pagination(app)))

    def test_list_out_must_not_nest_collections(self) -> None:
        app = self._app(
            {
                "app/modules/m/router.py": 'from fastapi import APIRouter\n'
                "from app.core.http.pagination import PageData\n"
                "from app.core.http.response import Envelope\n"
                "router = APIRouter()\n\n"
                '@router.get("/things", response_model=Envelope[PageData[ThingOut]])\n'
                "async def list_things() -> Envelope[PageData[ThingOut]]:\n    return None\n",
                "app/modules/m/schemas.py": "from pydantic import BaseModel\n\n\n"
                "class ThingOut(BaseModel):\n    id: str\n    items: list[str]\n",
            }
        )
        found = check_api_contract.check_list_out_no_nested_collection(app)
        self.assertIn("API-003", rules_of(found))

    def test_service_must_not_import_fastapi(self) -> None:
        app = self._app({"app/modules/m/service.py": "from fastapi import HTTPException\n"})
        self.assertIn("API-004", rules_of(check_api_contract.check_layer_leaks(app)))

    def test_router_must_not_import_sqlalchemy(self) -> None:
        app = self._app({"app/modules/m/router.py": "from sqlalchemy import select\n"})
        self.assertIn("API-005", rules_of(check_api_contract.check_layer_leaks(app)))

    def test_in_schema_must_not_carry_server_fields(self) -> None:
        app = self._app(
            {
                "app/modules/m/schemas.py": "from pydantic import BaseModel\n\n\n"
                "class FarmIn(BaseModel):\n    id: str\n    name: str\n"
            }
        )
        self.assertIn("API-006", rules_of(check_api_contract.check_in_schema_fields(app)))

    def test_bizerror_magic_number(self) -> None:
        app = self._app({"app/modules/m/service.py": "raise BizError(1201, 'dup')\n"})
        self.assertIn("API-007", rules_of(check_api_contract.check_bizerror_magic(app)))

    def test_bizerror_constant_passes(self) -> None:
        app = self._app({"app/modules/m/service.py": "raise BizError(MD_NOT_FOUND, 'dup')\n"})
        self.assertEqual(check_api_contract.check_bizerror_magic(app), [])

    def test_exemption_comment_suppresses(self) -> None:
        app = self._app(
            {
                "app/modules/m/service.py": "# guard: allow-API-007 测试豁免\n"
                "raise BizError(1201, 'dup')\n"
            }
        )
        self.assertEqual(check_api_contract.check_bizerror_magic(app), [])


class DbRulesTest(unittest.TestCase):
    """DB-*：外键索引、时区、浮点、表名、无界查询、拼 SQL、排序索引。"""

    def _app(self, files: dict[str, str]) -> Path:
        tmp = tempfile.mkdtemp()
        return build_tree(Path(tmp), files)

    def test_fk_without_index(self) -> None:
        app = self._app(
            {
                "app/modules/m/models.py": "from sqlalchemy import ForeignKey, String\n"
                "from sqlalchemy.orm import Mapped, mapped_column\n"
                "from app.db.base import Base, IdTimestampMixin\n\n\n"
                "class Plot(Base, IdTimestampMixin):\n"
                '    __tablename__ = "plot"\n'
                '    farm_id: Mapped[str] = mapped_column(ForeignKey("farm.id"))\n'
            }
        )
        self.assertIn("DB-001", rules_of(check_db_schema.check_fk_index(app)))

    def test_fk_with_index_passes(self) -> None:
        app = self._app(
            {
                "app/modules/m/models.py": MODEL_GOOD.replace(
                    'name: Mapped[str] = mapped_column(String(64))',
                    'farm_id: Mapped[str] = mapped_column(ForeignKey("farm.id"), index=True)',
                )
            }
        )
        self.assertEqual(check_db_schema.check_fk_index(app), [])

    def test_datetime_must_be_timezone_aware(self) -> None:
        app = self._app(
            {
                "app/modules/m/models.py": "from sqlalchemy import DateTime\n"
                "from sqlalchemy.orm import Mapped, mapped_column\n"
                "from app.db.base import Base\n\n\n"
                "class T(Base):\n"
                '    __tablename__ = "t"\n'
                "    at: Mapped[object] = mapped_column(DateTime())\n"
            }
        )
        self.assertIn("DB-002", rules_of(check_db_schema.check_datetime_timezone(app)))

    def test_float_is_banned(self) -> None:
        app = self._app(
            {
                "app/modules/m/models.py": "from sqlalchemy import Float\n"
                "from sqlalchemy.orm import Mapped, mapped_column\n"
                "from app.db.base import Base\n\n\n"
                "class T(Base):\n"
                '    __tablename__ = "t"\n'
                "    amount: Mapped[float] = mapped_column(Float())\n"
            }
        )
        self.assertIn("DB-003", rules_of(check_db_schema.check_float(app)))

    def test_plural_table_name_warns(self) -> None:
        app = self._app(
            {
                "app/modules/m/models.py": "from app.db.base import Base, IdTimestampMixin\n\n\n"
                "class Farm(Base, IdTimestampMixin):\n"
                '    __tablename__ = "farms"\n'
            }
        )
        found = check_db_schema.check_table_names(app)
        self.assertEqual(rules_of(found), ["DB-004"])
        self.assertEqual(found[0].level, LEVEL_WARN)

    def test_list_query_without_limit(self) -> None:
        app = self._app(
            {
                "app/modules/m/repo.py": "async def list_farms(session):\n"
                "    return await session.scalars(select(Farm))\n"
            }
        )
        self.assertIn("DB-005", rules_of(check_db_schema.check_repo_limit(app)))

    def test_select_star_banned(self) -> None:
        app = self._app({"app/modules/m/repo.py": 'stmt = text("SELECT * FROM farm")\n'})
        self.assertIn("DB-006", rules_of(check_db_schema.check_star_select(app)))

    def test_sql_fstring_banned(self) -> None:
        app = self._app({"app/modules/m/repo.py": 'await session.execute(f"select {x}")\n'})
        self.assertIn("DB-007", rules_of(check_db_schema.check_sql_string_interp(app)))

    def test_order_by_unindexed_column_warns(self) -> None:
        app = self._app(
            {
                "app/db/base.py": "class IdTimestampMixin:\n"
                "    created_at: object = mapped_column(index=False)\n",
                "app/modules/m/models.py": "from app.db.base import Base, IdTimestampMixin\n\n\n"
                "class Farm(Base, IdTimestampMixin):\n"
                '    __tablename__ = "farm"\n'
                "    name: object = mapped_column(index=True)\n",
                "app/modules/m/repo.py": "stmt = select(Farm).order_by(Farm.created_at.desc())\n",
            }
        )
        found = check_db_schema.check_order_by_index(app)
        self.assertEqual(rules_of(found), ["DB-008"])

    def test_order_by_indexed_column_passes(self) -> None:
        app = self._app(
            {
                "app/db/base.py": "class IdTimestampMixin:\n"
                "    created_at: object = mapped_column(index=True)\n",
                "app/modules/m/models.py": "from app.db.base import Base, IdTimestampMixin\n\n\n"
                "class Farm(Base, IdTimestampMixin):\n"
                '    __tablename__ = "farm"\n',
                "app/modules/m/repo.py": "stmt = select(Farm).order_by(Farm.created_at.desc())\n",
            }
        )
        self.assertEqual(check_db_schema.check_order_by_index(app), [])


class BasicRulesTest(unittest.TestCase):
    """BASIC-*：CHECK 约束、TS enum（曾因缺 import 静默失效，必须有断言兜住）。"""

    def test_check_constraint_detected(self) -> None:
        import check_basics

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_tree(
                root,
                {"app/modules/m/models.py": "from sqlalchemy import CheckConstraint\n"},
            )
            found = check_basics.check_check_constraint([root / "app"])
            self.assertEqual(rules_of(found), ["BASIC-001"])

    def test_check_constraint_absent_passes(self) -> None:
        import check_basics

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_tree(root, {"app/modules/m/models.py": MODEL_GOOD})
            self.assertEqual(check_basics.check_check_constraint([root / "app"]), [])

    def test_ts_enum_detected(self) -> None:
        import check_basics

        with tempfile.TemporaryDirectory() as tmp:
            web = Path(tmp) / "src"
            build_tree(web, {"a.tsx": "enum Platform {\n  JD = 'jd',\n}\n"})
            found = check_basics.check_ts_enum(web)
            self.assertEqual(rules_of(found), ["BASIC-002"])

    def test_ts_as_const_passes(self) -> None:
        import check_basics

        with tempfile.TemporaryDirectory() as tmp:
            web = Path(tmp) / "src"
            build_tree(web, {"a.ts": "export const Platform = { JD: 'jd' } as const;\n"})
            self.assertEqual(check_basics.check_ts_enum(web), [])


class FrontendRulesTest(unittest.TestCase):
    """FE-*：轮询实现方式（§5.1）与组件行数（§2.1）。"""

    def _web(self, files: dict[str, str]) -> Path:
        web = Path(tempfile.mkdtemp()) / "src"
        build_tree(web, files)
        return web

    def test_set_interval_is_blocked(self) -> None:
        web = self._web({"a.tsx": "useEffect(() => setInterval(refresh, 3000), []);\n"})
        self.assertEqual(rules_of(check_frontend.check_no_manual_timer(web)), ["FE-001"])

    def test_set_timeout_is_warning_only(self) -> None:
        web = self._web({"a.tsx": "setTimeout(close, 300);\n"})
        found = check_frontend.check_no_manual_timer(web)
        self.assertEqual(rules_of(found), ["FE-001"])
        self.assertEqual(found[0].level, LEVEL_WARN)

    def test_fixed_polling_interval_blocked(self) -> None:
        web = self._web({"a.tsx": "useRequest(fetch, { pollingInterval: 3000 });\n"})
        self.assertEqual(rules_of(check_frontend.check_no_fixed_polling(web)), ["FE-002"])

    def test_stepped_polling_passes(self) -> None:
        web = self._web(
            {"a.tsx": "useRequest(fetch, { pollingInterval: step, pollingWhenHidden: false });\n"}
        )
        self.assertEqual(check_frontend.check_no_fixed_polling(web), [])

    def test_raw_fetch_blocked_outside_request_entry(self) -> None:
        web = self._web({"features/a.ts": "const res = await fetch('/api/x');\n"})
        self.assertEqual(rules_of(check_frontend.check_request_entry(web)), ["FE-003"])

    def test_request_entry_itself_allowed(self) -> None:
        web = self._web({"lib/request.ts": "const res = await fetch('/api/x');\n"})
        self.assertEqual(check_frontend.check_request_entry(web), [])

    def test_guard_allow_comment_suppresses(self) -> None:
        src = "# guard: allow-FE-002 豁免\nuseRequest(fetch, {pollingInterval: 3000});\n"
        web = self._web({"a.tsx": src})
        self.assertEqual(check_frontend.check_no_fixed_polling(web), [])

    def test_component_size_thresholds_and_exemptions(self) -> None:
        """FE-004：.tsx > 500 行 error，> 400 行 warn；.ts 与文件头块注释豁免不扫。"""
        err = check_frontend.check_component_file_sizes(self._web({"a/A.tsx": pad(501)}))
        self.assertEqual(rules_of(err), ["FE-004"])
        self.assertEqual(err[0].level, "error")
        warn = check_frontend.check_component_file_sizes(self._web({"a/A.tsx": pad(450)}))
        self.assertEqual(rules_of(warn), ["FE-004"])
        self.assertEqual(warn[0].level, LEVEL_WARN)
        passing = [
            {"a/A.tsx": pad(400)},
            {"a/services.ts": pad(501)},
            {"a/A.tsx": "/* # guard: allow-FE-004 临时豁免 */\n" + pad(501)},
        ]
        for files in passing:
            self.assertEqual(check_frontend.check_component_file_sizes(self._web(files)), [])


class DocRulesTest(unittest.TestCase):
    """DOC-001：涉及业务流程的文档必须内嵌流程执行图。"""

    DOC_WITH_FLOW_HEADING = (
        "# 模块设计\n\n## 2. 任务上报（核心流程）\n\n先选任务，再拍照提交。\n"
    )

    def _check(self, content: str):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "docs"
            build_tree(root, {"a.md": content})
            return check_docs.check_doc_flow_diagram([root])

    def test_flow_heading_without_diagram_reports(self) -> None:
        violations = self._check(self.DOC_WITH_FLOW_HEADING)
        self.assertEqual(rules_of(violations), ["DOC-001"])

    def test_mermaid_diagram_passes(self) -> None:
        content = (
            self.DOC_WITH_FLOW_HEADING
            + "\n```mermaid\nsequenceDiagram\n  用户->>系统: 上报\n```\n"
        )
        self.assertEqual(self._check(content), [])

    def test_text_flow_diagram_passes(self) -> None:
        content = self.DOC_WITH_FLOW_HEADING + (
            "\n```text\n有可用字幕？ → 用字幕，结束\n        ↓ 没有，且任务允许 ASR\n准备好音频\n"
            "        ├─ 开关打开？ → 调 ASR\n        └─ 按原流程入库\n```\n"
        )
        self.assertEqual(self._check(content), [])

    def test_no_flow_heading_passes(self) -> None:
        content = "# 设计\n\n这条链路很完整，但只在正文里提到，没有流程标题。\n"
        self.assertEqual(self._check(content), [])

    def test_non_flow_mermaid_does_not_count(self) -> None:
        content = self.DOC_WITH_FLOW_HEADING + "\n```mermaid\npie title 占比\n  \"甲\" : 50\n```\n"
        self.assertEqual(rules_of(self._check(content)), ["DOC-001"])

    def test_heading_inside_fence_ignored(self) -> None:
        content = "# 设计\n\n```text\n## 任务流程示例\nplain line\n```\n"
        self.assertEqual(self._check(content), [])

    def test_file_exemption_passes(self) -> None:
        content = "<!-- guard: allow-DOC-001 流程另行评审 -->\n" + self.DOC_WITH_FLOW_HEADING
        self.assertEqual(self._check(content), [])


class CommentRulesTest(unittest.TestCase):
    """COMMENT-001~003：docstring 行数、字段 JSDoc、变更日期注记。"""

    def _py(self, content: str):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "app"
            build_tree(app, {"m.py": content})
            return check_comments.check_py_docstrings(app)

    def _ts(self, content: str):
        with tempfile.TemporaryDirectory() as tmp:
            web = Path(tmp) / "src"
            build_tree(web, {"a.tsx": content})
            return check_comments.check_ts_docs(web)

    def _notes(self, py: str = "", ts: str = ""):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "api"
            build_tree(app, {"m.py": py})
            web = Path(tmp) / "web"
            build_tree(web, {"a.tsx": ts})
            return check_comments.check_change_notes(app, web)

    def test_function_docstring_over_three_lines_reports(self) -> None:
        found = self._py('def f():\n    """a\n\n    b\n    c\n    d\n    """\n')
        self.assertEqual(rules_of(found), ["COMMENT-001"])

    def test_function_docstring_three_lines_passes(self) -> None:
        self.assertEqual(self._py('def f():\n    """a\n\n    b\n    """\n'), [])

    def test_module_docstring_exempt(self) -> None:
        self.assertEqual(self._py('"""a\n\nb\nc\nd\n"""\n'), [])

    def test_ts_function_jsdoc_over_three_lines_reports(self) -> None:
        content = "/**\n * a\n * b\n * c\n * d\n */\nexport function Foo() {}\n"
        self.assertEqual(rules_of(self._ts(content)), ["COMMENT-001"])

    def test_ts_field_jsdoc_over_one_line_reports(self) -> None:
        content = "interface A {\n  /**\n   * a\n   * b\n   */\n  name: string;\n}\n"
        self.assertEqual(rules_of(self._ts(content)), ["COMMENT-002"])

    def test_ts_single_line_docs_pass(self) -> None:
        content = (
            "/** 组件职责 */\nexport function Foo() {}\n"
            "interface A {\n  /** 字段含义 */\n  name: string;\n}\n"
        )
        self.assertEqual(self._ts(content), [])

    def test_change_date_note_reports(self) -> None:
        self.assertEqual(rules_of(self._notes(py="# 2026-12-17 新增缓存\n")), ["COMMENT-003"])

    def test_decision_reference_passes(self) -> None:
        self.assertEqual(self._notes(py="# TTL 口径（决策 2026-12-14 §2.1）\n"), [])

    def test_docs_path_passes(self) -> None:
        self.assertEqual(
            self._notes(ts="// 契约见 docs/决策/2026-12-17-家庭经营定位.md\n"), []
        )

    def test_guard_allow_suppresses(self) -> None:
        content = "# guard: allow-COMMENT-003 演示豁免\n# 2026-12-17 新增缓存\n"
        self.assertEqual(self._notes(py=content), [])


class RealRepoTest(unittest.TestCase):
    """集成：真实仓库必须零违规（预警允许），防止规范与代码再次漂移。"""

    def test_real_repo_has_no_error_level_violation(self) -> None:
        import check_conventions

        violations, _ = check_conventions.collect()
        errors = [v.render(REPO_ROOT) for v in violations if v.level != LEVEL_WARN]
        self.assertEqual(errors, [], "真实仓库存在违规：\n" + "\n".join(errors))


if __name__ == "__main__":
    unittest.main(verbosity=2)
