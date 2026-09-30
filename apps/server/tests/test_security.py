from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hash_roundtrip():
    h = hash_password("s3cret")
    assert h != "s3cret"
    assert verify_password("s3cret", h) is True
    assert verify_password("wrong", h) is False


def test_jwt_roundtrip():
    settings = get_settings()
    token = create_access_token("admin", settings.jwt_secret, settings.jwt_algorithm, 5)
    payload = decode_access_token(token, settings.jwt_secret, settings.jwt_algorithm)
    assert payload is not None
    assert payload["sub"] == "admin"


def test_jwt_bad_secret_rejected():
    settings = get_settings()
    token = create_access_token("admin", settings.jwt_secret, settings.jwt_algorithm, 5)
    assert decode_access_token(token, "other-secret", settings.jwt_algorithm) is None
