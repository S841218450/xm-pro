"""失败快照：被目标站拒绝时留存页面片段（落本地卷 + file_asset 行）。"""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.files import save_text
from app.modules.system.models import FileAsset, JobRun

from ..models import CollectSubtask

ASSET_KIND = "collect_failure_html"


async def save_failure_snapshot(
    session: AsyncSession, run: JobRun, subtask: CollectSubtask, html: str
) -> FileAsset:
    """写 `collect_failure/{run_id}/*.html`，返回已 flush 的资产行。"""
    relative = f"collect_failure/{run.id}/{uuid4().hex}.html"
    path, size = await save_text(relative, html)
    asset = FileAsset(
        kind=ASSET_KIND,
        path=path,
        content_type="text/html",
        size_bytes=size,
        ref_type="job_run",
        ref_id=run.id,
        meta={"collector_code": subtask.collector_code, "run_id": run.id},
    )
    session.add(asset)
    await session.flush()
    return asset
