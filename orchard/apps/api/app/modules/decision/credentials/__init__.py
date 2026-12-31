"""采集凭证存储：按采集器隔离的加密 cookie。"""

from .cookie_store import CookieStore, CookieStoreError

__all__ = ["CookieStore", "CookieStoreError"]
