"""B2 cookie 加密存储：按采集器隔离、0600、原子写、密文不含明文。"""

import stat

import pytest
from cryptography.fernet import Fernet

from app.modules.decision.credentials import CookieStore, CookieStoreError

COOKIES = [
    {"name": "pt_key", "value": "super-secret-value", "domain": ".jd.com", "path": "/"},
    {"name": "pt_pin", "value": "tester", "domain": ".jd.com", "path": "/"},
]


def _store(tmp_path, key: str) -> CookieStore:
    return CookieStore(key=key, directory=tmp_path / "cookies")


def test_save_load_roundtrip_and_permissions(tmp_path) -> None:
    key = Fernet.generate_key().decode()
    store = _store(tmp_path, key)

    store.save("jd_detail", COOKIES)

    path = tmp_path / "cookies" / "jd_detail.cookie"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE((tmp_path / "cookies").stat().st_mode) == 0o700
    raw = path.read_bytes()
    assert b"super-secret-value" not in raw and b"pt_key" not in raw
    assert store.load("jd_detail") == COOKIES
    assert store.cookie_header("jd_detail") == {"pt_key": "super-secret-value", "pt_pin": "tester"}


def test_overwrite_and_delete(tmp_path) -> None:
    store = _store(tmp_path, Fernet.generate_key().decode())
    store.save("jd_detail", COOKIES[:1])
    store.save("jd_detail", COOKIES)
    assert len(store.load("jd_detail")) == 2
    assert store.delete("jd_detail") is True
    assert store.delete("jd_detail") is False
    assert store.load("jd_detail") == []


def test_missing_or_bad_key_raises(tmp_path) -> None:
    with pytest.raises(CookieStoreError):
        _store(tmp_path, "").save("jd_detail", COOKIES)
    with pytest.raises(CookieStoreError):
        _store(tmp_path, "not-a-fernet-key").save("jd_detail", COOKIES)


def test_wrong_key_or_tamper_raises(tmp_path) -> None:
    store = _store(tmp_path, Fernet.generate_key().decode())
    store.save("jd_detail", COOKIES)
    other = _store(tmp_path, Fernet.generate_key().decode())
    with pytest.raises(CookieStoreError):
        other.load("jd_detail")


def test_invalid_collector_code_rejected(tmp_path) -> None:
    store = _store(tmp_path, Fernet.generate_key().decode())
    with pytest.raises(CookieStoreError):
        store.save("../escape", COOKIES)
