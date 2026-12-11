"""本地文件资产：路径锚定 apps/api 的 asset_dir，读写前校验不越界。"""

from __future__ import annotations

import asyncio
from pathlib import Path

from app.core.config import settings

# app/core/files.py → parents[2] = apps/api
_APP_ROOT = Path(__file__).resolve().parents[2]


def asset_root() -> Path:
    """资产根目录：相对路径锚定 apps/api，绝对路径原样使用。"""
    root = Path(settings.asset_dir)
    return root if root.is_absolute() else (_APP_ROOT / root)


def _resolve(relative_path: str) -> Path:
    root = asset_root().resolve()
    target = (root / relative_path).resolve()
    if root not in target.parents and target != root:
        raise ValueError(f"资产路径越界：{relative_path}")
    return target


async def save_text(relative_path: str, text: str) -> tuple[str, int]:
    """写入文本资产（阻塞 IO 走线程），返回 (相对路径, 字节数)。"""
    target = _resolve(relative_path)

    def _write() -> int:
        target.parent.mkdir(parents=True, exist_ok=True)
        data = text.encode("utf-8")
        target.write_bytes(data)
        return len(data)

    size = await asyncio.to_thread(_write)
    return relative_path, size


async def read_text(relative_path: str, *, limit_bytes: int = 20_000) -> str:
    """读取文本资产的前 N 字节（预览用，防大文件打满内存）。"""
    target = _resolve(relative_path)
    if not target.is_file():
        return ""

    def _read() -> str:
        with target.open("rb") as handle:
            return handle.read(limit_bytes).decode("utf-8", errors="replace")

    return await asyncio.to_thread(_read)


async def delete_files(relative_paths: list[str]) -> int:
    """删除一批资产文件；返回实际删除数（不存在也算成功）。"""
    targets = [_resolve(path) for path in relative_paths]

    def _delete() -> int:
        removed = 0
        for target in targets:
            if target.is_file():
                target.unlink()
                removed += 1
        return removed

    return await asyncio.to_thread(_delete)
