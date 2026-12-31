"""B 站 WBI 签名（web 端公开算法）：密钥重排 + 参数排序 md5，供 fetch 前 sign 钩子调用。

`nav` 接口即使未登录（code=-101）也返回 `data.wbi_img` 的 img_key/sub_key；
密钥每日轮换，按 TTL 缓存。签名算法为公开 web 端算法，非逆向。
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import replace
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from ...execution.failures import FailureKind
from ...execution.http_fetcher import FetchError
from ..base import FetchTarget

NAV_URL = "https://api.bilibili.com/x/web-interface/nav"
KEY_TTL_SECONDS = 6 * 3600

MIXIN_KEY_ENC_TAB = (
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
    33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40,
    61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11,
    36, 20, 34, 44, 52,
)
SPECIAL_CHARS = "!'()*"


def mixin_key(img_key: str, sub_key: str) -> str:
    """按固定置换表从 img_key+sub_key 取前 32 位。"""
    raw = img_key + sub_key
    return "".join(raw[i] for i in MIXIN_KEY_ENC_TAB if i < len(raw))[:32]


def sign_params(params: dict[str, Any], key: str, *, wts: int | None = None) -> dict[str, str]:
    """排序编码后拼上 wts 取 md5 → w_rid；返回含 wts/w_rid 的完整参数。"""
    signed: dict[str, str] = {}
    for name, value in params.items():
        if value is None:
            continue
        signed[name] = "".join(ch for ch in str(value) if ch not in SPECIAL_CHARS)
    signed["wts"] = str(int(wts if wts is not None else time.time()))
    query = urlencode(sorted(signed.items()))
    signed["w_rid"] = hashlib.md5((query + key).encode()).hexdigest()
    return signed


def sign_url(url: str, key: str, *, wts: int | None = None) -> str:
    """给已有查询串补 wts/w_rid（其余参数原样保留并重新排序编码）。"""
    parts = urlsplit(url)
    params = dict(parse_qsl(parts.query, keep_blank_values=True))
    signed = sign_params(params, key, wts=wts)
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(sorted(signed.items())), parts.fragment)
    )


def extract_wbi_keys(nav_body: str) -> tuple[str, str]:
    """从 nav 响应取 img_key/sub_key（未登录 code=-101 也有 wbi_img）。"""
    try:
        payload = json.loads(nav_body)
    except ValueError as exc:
        raise FetchError("B 站 nav 响应不是 JSON", failure_kind=FailureKind.HTTP_ERROR) from exc
    data = payload.get("data") if isinstance(payload, dict) else None
    wbi_img = (data or {}).get("wbi_img") if isinstance(data, dict) else None
    img_url = str((wbi_img or {}).get("img_url") or "")
    sub_url = str((wbi_img or {}).get("sub_url") or "")
    if not img_url or not sub_url:
        raise FetchError("B 站 nav 未返回 wbi_img 密钥", failure_kind=FailureKind.HTTP_ERROR)
    return img_url.rsplit("/", 1)[-1].split(".")[0], sub_url.rsplit("/", 1)[-1].split(".")[0]


class WbiKeyStore:
    """nav 密钥的内存缓存（按进程、按 TTL 刷新）。"""

    def __init__(self, ttl_seconds: int = KEY_TTL_SECONDS) -> None:
        self._ttl = ttl_seconds
        self._cached: tuple[str, str, float] | None = None

    async def key(self, fetcher: Any, headers: dict[str, str]) -> str:
        """取 mixin key；过期或未取过时用同一 fetcher 请求 nav。"""
        now = time.monotonic()
        if self._cached is not None and self._cached[2] > now:
            return mixin_key(self._cached[0], self._cached[1])
        body = await fetcher.fetch(FetchTarget(url=NAV_URL, headers=headers))
        img_key, sub_key = extract_wbi_keys(body)
        self._cached = (img_key, sub_key, now + self._ttl)
        return mixin_key(img_key, sub_key)

    async def sign(self, target: FetchTarget, fetcher: Any) -> FetchTarget:
        """sign 钩子：给 target.url 补 wts/w_rid，返回最终 target。"""
        key = await self.key(fetcher, dict(target.headers))
        return replace(target, url=sign_url(target.url, key))
