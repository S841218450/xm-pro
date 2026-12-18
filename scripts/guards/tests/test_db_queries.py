#!/usr/bin/env python3
"""DB-009 守门自测：for 循环内禁止逐条 session 查询（N+1）。

运行：
    python3 scripts/guards/tests/test_db_queries.py
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

GUARDS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GUARDS_DIR))

import check_db_schema  # noqa: E402


def build_tree(root: Path, files: dict[str, str]) -> Path:
    """在临时目录里造最小文件树，返回 **api app 目录**（root/app）。"""
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root / "app"


class DbLoopRulesTest(unittest.TestCase):
    """DB-009：循环内逐条查询报错，循环外批量查询通过。"""

    def _app(self, files: dict[str, str]) -> Path:
        tmp = tempfile.mkdtemp()
        return build_tree(Path(tmp), files)

    def test_loop_single_query_reports(self) -> None:
        app = self._app(
            {
                "app/modules/m/service.py": "async def f(session, items):\n"
                "    for item in items:\n"
                "        await session.scalar(select(1))\n"
            }
        )
        found = check_db_schema.check_loop_queries(app)
        self.assertEqual([v.rule for v in found], ["DB-009"])

    def test_batch_query_outside_loop_passes(self) -> None:
        app = self._app(
            {
                "app/modules/m/service.py": "async def f(session, items):\n"
                "    rows = await session.scalars(select(1))\n"
                "    for item in items:\n"
                "        item.seen = True\n"
                "    return rows\n"
            }
        )
        self.assertEqual(check_db_schema.check_loop_queries(app), [])

    def test_while_batch_loop_passes(self) -> None:
        app = self._app(
            {
                "app/modules/m/service.py": "async def f(session):\n"
                "    while True:\n"
                "        rows = await session.scalars(select(1))\n"
                "        if not rows:\n"
                "            break\n"
            }
        )
        self.assertEqual(check_db_schema.check_loop_queries(app), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
