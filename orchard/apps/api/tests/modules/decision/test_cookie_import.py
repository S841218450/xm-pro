"""B2b cookie 导入：Playwright storage_state / 裸列表、域名过滤、登录态校验。"""

import json

from cryptography.fernet import Fernet

from app.modules.decision.credentials import CookieStore
from app.modules.decision.credentials.cookie_import import (
    CookieImportError,
    import_cookies,
)

JD_COOKIES = {
    "cookies": [
        {"name": "pt_key", "value": "secret-key", "domain": ".jd.com", "path": "/",
         "expires": 1999999999, "httpOnly": True, "secure": True, "sameSite": "None"},
        {"name": "pt_pin", "value": "tester", "domain": "www.jd.com", "path": "/"},
        {"name": "other", "value": "x", "domain": "example.com", "path": "/"},
        {"name": "evil", "value": "x", "domain": "notjd.com", "path": "/"},
    ]
}


def _store(tmp_path) -> CookieStore:
    return CookieStore(key=Fernet.generate_key().decode(), directory=tmp_path / "cookies")


def test_import_filters_domain_and_validates_login(tmp_path) -> None:
    src = tmp_path / "state.json"
    src.write_text(json.dumps(JD_COOKIES), encoding="utf-8")
    store = _store(tmp_path)

    summary = import_cookies(store, "jd_detail", src)

    assert summary["imported"] == 2
    assert summary["logged_in"] is True and summary["missing"] == []
    assert summary["domains"] == [".jd.com", "www.jd.com"]
    saved = store.load("jd_detail")
    assert {item["name"] for item in saved} == {"pt_key", "pt_pin"}
    assert all("value" not in item or item["value"] for item in saved)


def test_missing_required_cookie_is_reported(tmp_path) -> None:
    src = tmp_path / "state.json"
    src.write_text(
        json.dumps([{"name": "pt_pin", "value": "tester", "domain": ".jd.com"}]), encoding="utf-8"
    )
    summary = import_cookies(_store(tmp_path), "jd_detail", src)
    assert summary["logged_in"] is False and summary["missing"] == ["pt_key"]


def test_no_matching_domain_raises_without_saving(tmp_path) -> None:
    src = tmp_path / "state.json"
    src.write_text(json.dumps([{"name": "x", "value": "1", "domain": "example.com"}]),
                   encoding="utf-8")
    store = _store(tmp_path)
    try:
        import_cookies(store, "jd_detail", src)
    except CookieImportError:
        pass
    else:
        raise AssertionError("应抛 CookieImportError")
    assert store.load("jd_detail") == []


def test_unknown_collector_raises(tmp_path) -> None:
    src = tmp_path / "state.json"
    src.write_text(json.dumps(JD_COOKIES), encoding="utf-8")
    try:
        import_cookies(_store(tmp_path), "no_such_collector", src)
    except CookieImportError:
        return
    raise AssertionError("未配置域名的采集器应拒绝导入")
