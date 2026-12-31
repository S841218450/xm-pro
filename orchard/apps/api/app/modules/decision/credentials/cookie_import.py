"""把浏览器导出的 cookie JSON 导入加密存储：域名过滤 + 登录态关键 cookie 校验。

支持 Playwright storage_state `{cookies:[...]}` 或裸 cookie 列表；只返回/打印
条数、域名与缺失项，绝不打印 cookie 值。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .cookie_store import CookieStore

# 每个采集器允许导入的 cookie 域后缀与登录态必须存在的 cookie 名
COLLECTOR_DOMAINS: dict[str, tuple[str, ...]] = {"jd_detail": ("jd.com",)}
COLLECTOR_REQUIRED_COOKIES: dict[str, tuple[str, ...]] = {"jd_detail": ("pt_key", "pt_pin")}
KEEP_FIELDS = ("name", "value", "domain", "path", "expires", "httpOnly", "secure", "sameSite")


class CookieImportError(RuntimeError):
    """导入失败：格式不认识、没有匹配域名的 cookie 等。"""


def _domain_match(domain: str, suffix: str) -> bool:
    bare = domain.lstrip(".").lower()
    target = suffix.lstrip(".").lower()
    return bare == target or bare.endswith(f".{target}")


def read_exported_cookies(path: str | Path) -> list[dict[str, Any]]:
    """读取导出的 cookie JSON（Playwright storage_state 或裸列表）。"""
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CookieImportError(f"cookie 导出文件不可读：{path}") from exc
    items = payload.get("cookies") if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        raise CookieImportError("cookie 导出文件格式不认识（需要 cookies 列表）")
    return [item for item in items if isinstance(item, dict) and item.get("name") is not None]


def normalize_cookie(item: dict[str, Any]) -> dict[str, Any]:
    """保留白名单字段；缺省 path=/。expires 兼容 Chrome 的 expirationDate。"""
    normalized: dict[str, Any] = {}
    for key in KEEP_FIELDS:
        if key in item:
            normalized[key] = item[key]
    if "expires" not in normalized and "expirationDate" in item:
        normalized["expires"] = item["expirationDate"]
    normalized.setdefault("path", "/")
    return normalized


def import_cookies(
    store: CookieStore, collector_code: str, source_path: str | Path
) -> dict[str, Any]:
    """过滤域名 → 加密保存 → 校验登录态关键 cookie；返回摘要（无 cookie 值）。"""
    suffixes = COLLECTOR_DOMAINS.get(collector_code, ())
    if not suffixes:
        raise CookieImportError(f"未配置该采集器的允许域名：{collector_code}")

    raw = read_exported_cookies(source_path)
    matched = [
        normalize_cookie(item)
        for item in raw
        if item.get("domain") and any(_domain_match(str(item["domain"]), s) for s in suffixes)
    ]
    if not matched:
        raise CookieImportError("导出文件中没有匹配允许域名的 cookie")

    store.save(collector_code, matched)

    names = {str(item["name"]) for item in matched}
    required = COLLECTOR_REQUIRED_COOKIES.get(collector_code, ())
    missing = [name for name in required if name not in names]
    return {
        "collector": collector_code,
        "imported": len(matched),
        "domains": sorted({str(item.get("domain", "")) for item in matched}),
        "logged_in": not missing,
        "missing": missing,
    }
