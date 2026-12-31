"""把浏览器导出的 cookie JSON 导入加密存储（只输出条数/域名/校验，不打印值）。

用法（在 orchard/apps/api 下，先配好 .env 的 COLLECT_COOKIE_KEY）：
    uv run python scripts/import_cookies.py jd_detail /path/to/storage_state.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.modules.decision.credentials.cookie_import import (  # noqa: E402
    CookieImportError,
    import_cookies,
)
from app.modules.decision.credentials.cookie_store import (  # noqa: E402
    CookieStore,
    CookieStoreError,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="导入浏览器导出的 cookie 到加密存储")
    parser.add_argument("collector_code", help="采集器 code（如 jd_detail）")
    parser.add_argument("cookies_json", help="Playwright storage_state 或 cookie 列表 JSON")
    args = parser.parse_args()

    try:
        summary = import_cookies(CookieStore(), args.collector_code, args.cookies_json)
    except (CookieImportError, CookieStoreError) as exc:
        print(f"[fail] {exc}", file=sys.stderr)
        return 1
    print(f"[ok] 导入 {summary['imported']} 条 cookie，域名：{', '.join(summary['domains'])}")
    if summary["logged_in"]:
        print("[ok] 登录态关键 cookie 校验通过")
        return 0
    print(f"[warn] 缺少登录态关键 cookie：{', '.join(summary['missing'])}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
