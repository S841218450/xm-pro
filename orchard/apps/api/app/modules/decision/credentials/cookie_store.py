"""采集凭证：按采集器隔离的 cookie 加密文件存储（Fernet，密钥只走环境变量）。

文件 `{collect_cookie_dir}/{collector_code}.cookie`，目录 0700 / 文件 0600，原子写；
只存 name/value/domain/path 等 cookie 字段，永不进日志、事件与业务库。
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

COLLECTOR_CODE_RE = re.compile(r"^[a-z0-9_]+$")
FILE_VERSION = 1


class CookieStoreError(RuntimeError):
    """cookie 存取失败（缺少/非法密钥、解密失败等）。"""


class CookieStore:
    """按采集器隔离的加密 cookie 存储。"""

    def __init__(self, *, key: str | None = None, directory: str | Path | None = None) -> None:
        self._key = settings.collect_cookie_key if key is None else key
        self._dir = Path(settings.collect_cookie_dir if directory is None else directory)

    def _cipher(self) -> Fernet:
        if not self._key:
            raise CookieStoreError("缺少 COLLECT_COOKIE_KEY（在 .env 配置 Fernet 密钥）")
        try:
            return Fernet(self._key.encode() if isinstance(self._key, str) else self._key)
        except Exception as exc:  # noqa: BLE001 - 非法密钥统一收口
            raise CookieStoreError(
                "COLLECT_COOKIE_KEY 不是合法 Fernet 密钥（32 字节 urlsafe-base64）"
            ) from exc

    def _path(self, collector_code: str) -> Path:
        if not COLLECTOR_CODE_RE.match(collector_code):
            raise CookieStoreError(f"非法采集器 code：{collector_code!r}")
        return self._dir / f"{collector_code}.cookie"

    def save(self, collector_code: str, cookies: list[dict[str, Any]]) -> None:
        """加密写入该采集器的 cookie 列表（覆盖旧值；权限 0600、原子替换）。"""
        payload = json.dumps(
            {"v": FILE_VERSION, "collector": collector_code, "cookies": cookies},
            ensure_ascii=False,
        ).encode("utf-8")
        token = self._cipher().encrypt(payload)
        path = self._path(collector_code)
        self._dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self._dir, 0o700)
        fd, tmp = tempfile.mkstemp(dir=self._dir, prefix=".cookie-")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(token)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(tmp, 0o600)
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def load(self, collector_code: str) -> list[dict[str, Any]]:
        """读该采集器的 cookie 列表；不存在返回空列表，解密失败抛 CookieStoreError。"""
        path = self._path(collector_code)
        if not path.is_file():
            return []
        try:
            raw = self._cipher().decrypt(path.read_bytes())
            payload = json.loads(raw.decode("utf-8"))
        except InvalidToken as exc:
            raise CookieStoreError("cookie 文件解密失败（密钥不匹配或文件损坏）") from exc
        except (ValueError, OSError) as exc:
            raise CookieStoreError(f"cookie 文件不可读：{path.name}") from exc
        cookies = payload.get("cookies") if isinstance(payload, dict) else None
        return list(cookies) if isinstance(cookies, list) else []

    def delete(self, collector_code: str) -> bool:
        """删除该采集器的 cookie 文件；不存在返回 False。"""
        path = self._path(collector_code)
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    def cookie_header(self, collector_code: str) -> dict[str, str]:
        """name→value 扁平字典（供 `FetchTarget.cookies` 槽位注入）。"""
        result: dict[str, str] = {}
        for item in self.load(collector_code):
            name = item.get("name") if isinstance(item, dict) else None
            value = item.get("value") if isinstance(item, dict) else None
            if name and value is not None:
                result[str(name)] = str(value)
        return result
