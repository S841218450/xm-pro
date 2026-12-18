#!/usr/bin/env python3
"""SYNC-* 守门自测：错误码注册表与前端文案表必须双向一致。

运行：
    python3 scripts/guards/tests/test_sync.py
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

GUARDS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GUARDS_DIR))

import check_sync  # noqa: E402


def build_tree(root: Path, files: dict[str, str]) -> Path:
    """在临时目录里造最小文件树，返回 **api app 目录**（root/app）。"""
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root / "app"


class SyncRulesTest(unittest.TestCase):
    """SYNC-001：`error_codes.py` 与 `CODE_TEXT` 键双向比对。"""

    def _run(self, py: str, ts: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            api_app = build_tree(root / "api", {"app/core/http/error_codes.py": py})
            shared = root / "shared"
            shared.mkdir()
            (shared / "statusText.ts").write_text(ts, encoding="utf-8")
            found, _ = check_sync.run(api_app, shared)
            return [v.rule for v in found]

    def test_python_code_missing_text_reports(self) -> None:
        py = "NOT_FOUND = 1004\n"
        ts = "export const CODE_TEXT: Record<number, string> = {};\n"
        self.assertEqual(self._run(py, ts), ["SYNC-001"])

    def test_text_key_missing_python_reports(self) -> None:
        py = "NOT_FOUND = 1004\n"
        ts = (
            "export const CODE_TEXT: Record<number, string> = {\n"
            "  1004: \"x\",\n  9999: \"y\",\n};\n"
        )
        self.assertEqual(self._run(py, ts), ["SYNC-001"])

    def test_both_sides_match_passes(self) -> None:
        py = "NOT_FOUND = 1004\n"
        ts = "export const CODE_TEXT: Record<number, string> = {\n  1004: \"x\",\n};\n"
        self.assertEqual(self._run(py, ts), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
