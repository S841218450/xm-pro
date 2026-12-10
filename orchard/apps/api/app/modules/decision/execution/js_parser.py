"""Node 桥：把纯 JS 解析器（packages/extractor）接进 Python 流程。

红线：解析逻辑只写一份，放在 `packages/extractor`（无依赖纯 JS）；Python 侧
不重写解析，只通过子进程 stdin/stdout 交换 JSON。
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from ..pipeline import ParsedItem

RUNNER_RELATIVE = Path("packages") / "extractor" / "run_parser.mjs"


class ParserUnavailable(RuntimeError):
    """Node 或解析入口不可用（部署缺 Node 时给出明确原因，而不是静默空结果）。"""


class ParserError(RuntimeError):
    """解析器执行失败（HTML 结构变化、JS 抛错、输出非 JSON）。"""


def default_runner() -> Path:
    """从当前文件向上找到仓库根，定位 extractor 的 Node 入口。"""
    for parent in Path(__file__).resolve().parents:
        candidate = parent / RUNNER_RELATIVE
        if candidate.is_file():
            return candidate
    raise ParserUnavailable(f"找不到解析入口 {RUNNER_RELATIVE}，请检查仓库结构")


class NodeParser:
    """实现 pipeline.Parser 协议：`await parse(parser_key=..., html=..., url=...)`。"""

    def __init__(
        self,
        *,
        node_binary: str = "node",
        runner: Path | None = None,
        timeout_seconds: float = 20.0,
    ) -> None:
        self._node = node_binary
        self._runner = runner
        self._timeout = timeout_seconds

    async def parse(self, *, parser_key: str, html: str, url: str) -> list[ParsedItem]:
        runner = self._runner or default_runner()
        payload = json.dumps({"parser_key": parser_key, "html": html, "url": url})
        try:
            proc = await asyncio.create_subprocess_exec(
                self._node,
                str(runner),
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as exc:
            raise ParserUnavailable(f"Node 不可用：{self._node}") from exc

        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(payload.encode("utf-8")), timeout=self._timeout
            )
        except TimeoutError as exc:
            proc.kill()
            raise ParserError(f"解析超时（>{self._timeout}s）：{parser_key}") from exc

        if proc.returncode != 0:
            detail = stdout.decode("utf-8", "replace") or stderr.decode("utf-8", "replace")
            raise ParserError(f"解析失败（{parser_key}）：{detail.strip()[:300]}")

        try:
            data = json.loads(stdout.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ParserError(f"解析输出不是 JSON：{parser_key}") from exc

        if "error" in data:
            raise ParserError(f"解析器报错（{parser_key}）：{data['error']}")

        return [_to_item(raw) for raw in data.get("items", [])]


def _to_item(raw: dict[str, Any]) -> ParsedItem:
    return ParsedItem(
        source_url=str(raw.get("source_url", "")),
        title=str(raw.get("title", "")).strip(),
        summary=raw.get("summary"),
        author=raw.get("author"),
        published_at=_parse_dt(raw.get("published_at")),
        source_name=raw.get("source_name"),
        extra={
            key: value
            for key, value in raw.items()
            if key
            not in {"source_url", "title", "summary", "author", "published_at", "source_name"}
        },
    )


def _parse_dt(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
