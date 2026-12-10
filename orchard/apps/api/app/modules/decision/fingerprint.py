"""指纹：政策/资讯/论坛的去重键。

口径（采集链路决策 §6）：优先用归一化 `source_url`；缺失时退化为
「标题 + 来源 + 发布日期」哈希。算法版本写进数据行，升级只影响新数据。
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from urllib.parse import urlsplit, urlunsplit

FINGERPRINT_ALGO = "v1"


def normalize_url(url: str) -> str:
    """去掉 query/fragment 与末尾斜杠，大小写不敏感地比较同源页面。"""
    parts = urlsplit(url.strip())
    path = parts.path.rstrip("/")
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, "", ""))


def fingerprint_for(
    *, source_url: str | None, title: str, source_name: str | None, published_at: datetime | None
) -> str:
    if source_url:
        basis = normalize_url(source_url)
    else:
        stamp = published_at.date().isoformat() if published_at else ""
        basis = f"{title.strip()}|{source_name or ''}|{stamp}"
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()
