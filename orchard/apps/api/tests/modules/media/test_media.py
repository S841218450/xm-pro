"""media 模块端到端：上传策略、签名直出、临时删除与过期清理。"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.files import asset_root
from app.core.http.error_codes import VALIDATION_ERROR
from app.core.http.exceptions import BizError
from app.core.snowflake import SnowflakeModule, snowflake_id
from app.core.utils import utc_now
from app.modules.media import repo as media_repo
from app.modules.media import service as media_service
from app.modules.media.cleanup import cleanup_expired_media
from app.modules.media.models import MediaAsset

pytestmark = pytest.mark.asyncio

UPLOAD = "/api/media/upload"
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 16
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 16


@pytest.fixture(autouse=True)
def _local_assets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "asset_dir", str(tmp_path))
    monkeypatch.setattr(settings, "storage_backend", "local")


async def _upload(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    *,
    policy: str = "task_photo",
    files: list[tuple[str, bytes, str]] | None = None,
) -> httpx.Response:
    files = files or [("a.jpg", JPEG, "image/jpeg")]
    return await client.post(
        UPLOAD,
        data={"policy": policy},
        files=[("files", item) for item in files],
        headers=headers,
    )


async def test_upload_and_signed_raw(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    body = (await _upload(client, admin_headers)).json()
    assert body["success"] is True, body
    asset = body["data"]["items"][0]["asset"]
    assert asset["kind"] == "task_photo"
    assert asset["status"] == "temp"
    assert asset["size_bytes"] == len(JPEG)
    assert asset["url"].startswith(f"/api/media/{asset['id']}/raw?")

    detail = (await client.get(f"/api/media/{asset['id']}", headers=admin_headers)).json()
    assert detail["data"]["content_type"] == "image/jpeg"

    raw = await client.get(asset["url"])
    assert raw.status_code == 200
    assert raw.content == JPEG
    assert raw.headers["content-type"] == "image/jpeg"

    # 绑定前可删，删除后不可再读
    deleted = await client.delete(f"/api/media/{asset['id']}", headers=admin_headers)
    assert deleted.json()["success"] is True
    gone = (await client.get(f"/api/media/{asset['id']}", headers=admin_headers)).json()
    assert gone["code"] == 1106


async def test_upload_policy_and_partial_success(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    # 非法类型逐文件报错，合法文件仍成功（部分成功）
    body = (
        await _upload(
            client,
            admin_headers,
            files=[
                ("bad.svg", b"<svg></svg>", "image/svg+xml"),
                ("ok.png", PNG, "image/png"),
            ],
        )
    ).json()["data"]["items"]
    assert body[0]["asset"] is None and body[0]["error_code"] == 1001
    assert body[1]["asset"]["content_type"] == "image/png"

    # 伪造扩展名（声明 png、内容为 jpeg）被魔数校验拦下
    forged = (await _upload(client, admin_headers, files=[("fake.png", JPEG, "image/png")])).json()[
        "data"
    ]["items"][0]
    assert forged["error_code"] == 1001

    # 单次超过策略上限直接 1001
    too_many = await _upload(
        client,
        admin_headers,
        files=[(f"{i}.jpg", JPEG, "image/jpeg") for i in range(4)],
    )
    assert too_many.json()["code"] == 1001


async def test_raw_signature_expired(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    asset = (await _upload(client, admin_headers)).json()["data"]["items"][0]["asset"]
    expired = asset["url"].split("?")[0] + "?sig=bad&exp=1"
    resp = await client.get(expired)
    assert resp.status_code == 403
    assert resp.json()["code"] == 1103


async def test_expired_temp_cleanup(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    asset = (await _upload(client, admin_headers)).json()["data"]["items"][0]["asset"]
    stored = asset_root() / f"farm/global/{utc_now():%Y/%m}/{asset['id']}.jpg"
    assert stored.is_file()

    async with session_factory() as session:
        row = await media_repo.get_asset(session, asset["id"])
        assert row is not None
        row.expires_at = utc_now() - timedelta(hours=1)
        await session.commit()

    async with session_factory() as session:
        removed = await cleanup_expired_media(session)
        await session.commit()
    assert removed == 1
    assert not stored.exists()

    async with session_factory() as session:
        assert await media_repo.get_asset(session, asset["id"]) is None


async def test_bind_assets_is_conditional_claim(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """temp→bound 只能成功一次；第二次绑定（含过期对象）必须失败。"""
    asset_id = snowflake_id(SnowflakeModule.MEDIA_ASSET)
    async with session_factory() as session:
        session.add(
            MediaAsset(
                id=asset_id,
                farm_id=None,
                kind="task_photo",
                storage="local",
                object_key="test/a.jpg",
                content_type="image/jpeg",
                size_bytes=1,
                hash="a" * 64,
                status="temp",
                expires_at=utc_now() + timedelta(hours=1),
            )
        )
        await session.commit()

    async with session_factory() as first:
        asset = await first.get(MediaAsset, asset_id)
        assert asset is not None
        await media_service.bind_assets(first, [asset], ref_type="task_report", ref_id="report-1")
        await first.commit()

    async with session_factory() as second:
        asset = await second.get(MediaAsset, asset_id)
        assert asset is not None
        with pytest.raises(BizError) as exc:
            await media_service.bind_assets(
                second, [asset], ref_type="task_report", ref_id="report-2"
            )
        assert exc.value.code == VALIDATION_ERROR
