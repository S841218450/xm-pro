"""任务上报端到端：部分完成/完成/冲突/照片绑定/材料/越权。"""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.http.error_codes import (
    PROD_REF_NOT_FOUND,
    PROD_REPORT_CONFLICT,
    PROD_TASK_ALREADY_DONE,
    SCOPE_NOT_FOUND,
    VALIDATION_ERROR,
)
from app.modules.auth.models import Role, SysUser
from app.modules.auth.security import hash_password
from tests.conftest import TEST_PASSWORD

pytestmark = pytest.mark.asyncio

FARMS = "/api/admin/masterdata/farms"
PLOTS = "/api/admin/masterdata/plots"
EMPLOYEES = "/api/admin/masterdata/employees"
TASKS = "/api/admin/production/tasks"
RECORDS = "/api/admin/production/work-records"
UPLOAD = "/api/media/upload"
REPORT = "/api/mobile/tasks/{task_id}/report"
HISTORY = "/api/mobile/tasks/{task_id}/reports"

PLANNED = "2026-03-10T08:00:00+08:00"
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 16


async def _data(resp: httpx.Response) -> dict:
    body = resp.json()
    assert body["success"] is True, body
    return body["data"]


async def _setup(
    client: httpx.AsyncClient, headers: dict[str, str], suffix: str = ""
) -> tuple[str, str, str, str]:
    farm_id = (
        await _data(
            await client.post(
                FARMS, json={"name": f"东山坡果园{suffix}"}, headers=headers
            )
        )
    )["id"]
    plot_id = (
        await _data(
            await client.post(
                PLOTS, json={"farm_id": farm_id, "name": "一号地"}, headers=headers
            )
        )
    )["id"]
    employee_id = (
        await _data(await client.post(EMPLOYEES, json={"name": "阿芳"}, headers=headers))
    )["id"]
    task_id = (
        await _data(
            await client.post(
                TASKS,
                json={
                    "plot_id": plot_id,
                    "type": "spray",
                    "title": "喷药",
                    "planned_at": PLANNED,
                    "assignee_id": employee_id,
                },
                headers=headers,
            )
        )
    )["id"]
    return farm_id, plot_id, employee_id, task_id


async def _upload_photo(
    client: httpx.AsyncClient, headers: dict[str, str]
) -> dict:
    body = await _data(
        await client.post(
            UPLOAD,
            data={"policy": "task_photo"},
            files=[("files", ("a.jpg", JPEG, "image/jpeg"))],
            headers=headers,
        )
    )
    return body["items"][0]["asset"]


async def test_partial_then_complete_and_history(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "asset_dir", str(tmp_path))
    _, plot_id, employee_id, task_id = await _setup(client, admin_headers)
    photo = await _upload_photo(client, admin_headers)

    partial = await _data(
        await client.post(
            REPORT.format(task_id=task_id),
            json={
                "progress": 40,
                "note": "今天先打一半",
                "effect": "same",
                "operator_employee_id": employee_id,
                "photo_asset_ids": [photo["id"]],
                "materials": [
                    {
                        "kind": "pesticide",
                        "material_name": "石硫合剂",
                        "quantity": "1.500",
                        "unit": "L",
                        "amount": "18.00",
                    }
                ],
            },
            headers=admin_headers,
        )
    )
    assert partial["report"]["progress"] == 40
    assert partial["report"]["effect"] == "same"
    assert partial["report"]["source"] == "manual"
    assert partial["task"]["status"] == "doing"
    assert partial["task"]["progress"] == 40
    assert partial["task"]["done_at"] is None
    assert partial["media"][0]["id"] == photo["id"]
    assert partial["media"][0]["url"].startswith("/api/media/")

    # 照片已绑定：媒体状态 bound，删除被拒
    bound = await _data(
        await client.get(f"/api/media/{photo['id']}", headers=admin_headers)
    )
    assert bound["status"] == "bound"
    denied = await client.delete(f"/api/media/{photo['id']}", headers=admin_headers)
    assert denied.json()["code"] == VALIDATION_ERROR

    # 材料落 work_record：带 task_id/effect，金额 Decimal
    records = await _data(
        await client.get(RECORDS, params={"plot_id": plot_id}, headers=admin_headers)
    )
    assert records["total"] == 1
    detail = await _data(
        await client.get(
            f"{RECORDS}/{records['list'][0]['id']}", headers=admin_headers
        )
    )
    assert detail["task_id"] == task_id
    assert detail["effect"] == "same"
    assert detail["operator_employee_id"] == employee_id

    # 历史分页
    history = await _data(
        await client.get(HISTORY.format(task_id=task_id), headers=admin_headers)
    )
    assert history["total"] == 1
    assert history["list"][0]["progress"] == 40

    done = await _data(
        await client.post(
            REPORT.format(task_id=task_id),
            json={"progress": 100},
            headers=admin_headers,
        )
    )
    assert done["task"]["status"] == "done"
    assert done["task"]["progress"] == 100
    assert done["task"]["done_at"] is not None

    again = await client.post(
        REPORT.format(task_id=task_id), json={"progress": 100}, headers=admin_headers
    )
    assert again.json()["code"] == PROD_TASK_ALREADY_DONE


async def test_conflict_operator_and_photo_limits(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "asset_dir", str(tmp_path))
    _, _, _, task_id = await _setup(client, admin_headers)

    await _data(
        await client.post(
            REPORT.format(task_id=task_id), json={"progress": 60}, headers=admin_headers
        )
    )
    conflict = await client.post(
        REPORT.format(task_id=task_id), json={"progress": 30}, headers=admin_headers
    )
    assert conflict.json()["code"] == PROD_REPORT_CONFLICT

    bad_operator = await client.post(
        REPORT.format(task_id=task_id),
        json={"progress": 70, "operator_employee_id": "not-exist"},
        headers=admin_headers,
    )
    assert bad_operator.json()["code"] == PROD_REF_NOT_FOUND

    too_many = await client.post(
        REPORT.format(task_id=task_id),
        json={"progress": 70, "photo_asset_ids": ["1", "2", "3", "4"]},
        headers=admin_headers,
    )
    assert too_many.json()["code"] == VALIDATION_ERROR


async def test_report_other_farm_is_scope_denied(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    farm_a, _, _, _ = await _setup(client, admin_headers, "A")
    _, _, _, task_b = await _setup(client, admin_headers, "B")

    async with session_factory() as session:
        role = Role(code="scoped_test", name="范围账号", permissions=[], is_builtin=False)
        session.add(role)
        await session.flush()
        session.add(
            SysUser(
                username="scoped_test",
                password_hash=hash_password(TEST_PASSWORD),
                name="范围账号",
                farm_id=farm_a,
                role_id=role.id,
            )
        )
        await session.commit()

    login = await client.post(
        "/api/admin/auth/login",
        json={"username": "scoped_test", "password": TEST_PASSWORD},
    )
    scoped = {"Authorization": f"Bearer {(await _data(login))['access_token']}"}

    denied = await client.post(
        REPORT.format(task_id=task_b), json={"progress": 10}, headers=scoped
    )
    assert denied.json()["code"] == SCOPE_NOT_FOUND
