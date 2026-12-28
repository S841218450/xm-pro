"""masterdata 模块端到端测试：果园/地块/品种/员工/客户 CRUD、软删、唯一性、权限。"""

import httpx
import pytest

from app.core.http.error_codes import (
    MD_FARM_HAS_PLOTS,
    MD_NAME_EXISTS,
    MD_NOT_FOUND,
    MD_REF_NOT_FOUND,
    VALIDATION_ERROR,
)

pytestmark = pytest.mark.asyncio

FARMS = "/api/admin/masterdata/farms"
PLOTS = "/api/admin/masterdata/plots"
VARIETIES = "/api/admin/masterdata/varieties"
EMPLOYEES = "/api/admin/masterdata/employees"
CUSTOMERS = "/api/admin/masterdata/customers"


async def test_farm_crud_flow(client: httpx.AsyncClient, admin_headers: dict[str, str]) -> None:
    # 新建
    resp = await client.post(
        FARMS,
        json={
            "name": "东山坡果园",
            "area_mu": "120.50",
            "address": "村东",
            "contact": "13800000000",
        },
        headers=admin_headers,
    )
    body = resp.json()
    assert body["success"] is True
    farm = body["data"]
    assert farm["id"].startswith("1001")  # 雪花前缀：果园 1001
    assert farm["area_mu"] == "120.50"

    # 列表
    resp = await client.get(FARMS, headers=admin_headers)
    data = resp.json()["data"]
    assert data["total"] == 1
    assert data["list"][0]["id"] == farm["id"]

    # 详情
    resp = await client.get(f"{FARMS}/{farm['id']}", headers=admin_headers)
    assert resp.json()["data"]["name"] == "东山坡果园"

    # 更新
    resp = await client.put(
        f"{FARMS}/{farm['id']}", json={"area_mu": "150.00"}, headers=admin_headers
    )
    assert resp.json()["data"]["area_mu"] == "150.00"

    # 重名
    resp = await client.post(FARMS, json={"name": "东山坡果园"}, headers=admin_headers)
    assert resp.json()["code"] == MD_NAME_EXISTS

    # 软删后不可见
    resp = await client.delete(f"{FARMS}/{farm['id']}", headers=admin_headers)
    assert resp.json()["success"] is True
    resp = await client.get(f"{FARMS}/{farm['id']}", headers=admin_headers)
    assert resp.json()["code"] == MD_NOT_FOUND

    # 删除后同名可重建
    resp = await client.post(FARMS, json={"name": "东山坡果园"}, headers=admin_headers)
    assert resp.json()["success"] is True


async def test_plot_requires_valid_farm(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    resp = await client.post(
        PLOTS, json={"farm_id": "1001-no-such-farm", "name": "一号地"}, headers=admin_headers
    )

    assert resp.json()["code"] == MD_REF_NOT_FOUND


async def test_plot_crud_and_farm_filter(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    farm_ids = []
    for name in ("北园", "南园"):
        resp = await client.post(FARMS, json={"name": name}, headers=admin_headers)
        farm_ids.append(resp.json()["data"]["id"])

    resp = await client.post(
        PLOTS,
        json={
            "farm_id": farm_ids[0],
            "name": "一号地",
            "area_mu": "8.25",
            "boundary_geojson": {"type": "Polygon", "coordinates": []},
            "soil_type": "沙壤土",
        },
        headers=admin_headers,
    )
    plot = resp.json()["data"]
    assert plot["id"].startswith("1002")
    assert plot["boundary_geojson"] == {"type": "Polygon", "coordinates": []}

    # 同果园重名
    resp = await client.post(
        PLOTS, json={"farm_id": farm_ids[0], "name": "一号地"}, headers=admin_headers
    )
    assert resp.json()["code"] == MD_NAME_EXISTS

    # 列表按果园过滤
    resp = await client.get(PLOTS, params={"farm_id": farm_ids[0]}, headers=admin_headers)
    assert resp.json()["data"]["total"] == 1
    resp = await client.get(PLOTS, params={"farm_id": farm_ids[1]}, headers=admin_headers)
    assert resp.json()["data"]["total"] == 0

    # 有地块时不允许删果园
    resp = await client.delete(f"{FARMS}/{farm_ids[0]}", headers=admin_headers)
    assert resp.json()["code"] == MD_FARM_HAS_PLOTS


async def test_variety_crud(client: httpx.AsyncClient, admin_headers: dict[str, str]) -> None:
    resp = await client.post(
        VARIETIES,
        json={"name": "红富士", "category": "仁果", "maturity_days": 180, "remark": "主栽"},
        headers=admin_headers,
    )
    variety = resp.json()["data"]
    assert variety["id"].startswith("1003")
    assert variety["maturity_days"] == 180

    resp = await client.post(VARIETIES, json={"name": "红富士"}, headers=admin_headers)
    assert resp.json()["code"] == MD_NAME_EXISTS

    resp = await client.put(
        f"{VARIETIES}/{variety['id']}", json={"maturity_days": 200}, headers=admin_headers
    )
    assert resp.json()["data"]["maturity_days"] == 200

    await client.delete(f"{VARIETIES}/{variety['id']}", headers=admin_headers)
    resp = await client.get(VARIETIES, headers=admin_headers)
    assert resp.json()["data"]["total"] == 0


async def test_employee_crud_and_status_filter(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    resp = await client.post(
        EMPLOYEES,
        json={"name": "李四", "phone": "13800000001", "role": "果树管理"},
        headers=admin_headers,
    )
    employee = resp.json()["data"]
    assert employee["id"].startswith("1006")  # 雪花前缀：员工 1006
    assert employee["status"] == "active"

    resp = await client.get(EMPLOYEES, params={"status": "active"}, headers=admin_headers)
    assert resp.json()["data"]["total"] == 1

    resp = await client.put(
        f"{EMPLOYEES}/{employee['id']}", json={"status": "inactive"}, headers=admin_headers
    )
    assert resp.json()["data"]["status"] == "inactive"

    resp = await client.get(EMPLOYEES, params={"status": "active"}, headers=admin_headers)
    assert resp.json()["data"]["total"] == 0
    resp = await client.get(EMPLOYEES, params={"status": "inactive"}, headers=admin_headers)
    assert resp.json()["data"]["total"] == 1

    # 状态只认英文短码（中文/未知码直接校验失败）
    resp = await client.post(
        EMPLOYEES, json={"name": "王五", "status": "在职"}, headers=admin_headers
    )
    assert resp.json()["code"] == VALIDATION_ERROR

    resp = await client.delete(f"{EMPLOYEES}/{employee['id']}", headers=admin_headers)
    assert resp.json()["success"] is True
    resp = await client.get(f"{EMPLOYEES}/{employee['id']}", headers=admin_headers)
    assert resp.json()["code"] == MD_NOT_FOUND


async def test_customer_crud_type_filter_and_name_unique(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    resp = await client.post(
        CUSTOMERS,
        json={"name": "南宁水果批发部", "phone": "13900000001", "type": "wholesale", "level": "A"},
        headers=admin_headers,
    )
    customer = resp.json()["data"]
    assert customer["id"].startswith("1008")  # 雪花前缀：客户 1008
    assert customer["type"] == "wholesale"

    # 类型默认个人
    resp = await client.post(CUSTOMERS, json={"name": "散客"}, headers=admin_headers)
    assert resp.json()["data"]["type"] == "individual"

    resp = await client.post(CUSTOMERS, json={"name": "南宁水果批发部"}, headers=admin_headers)
    assert resp.json()["code"] == MD_NAME_EXISTS

    resp = await client.get(CUSTOMERS, params={"type": "wholesale"}, headers=admin_headers)
    assert resp.json()["data"]["total"] == 1
    resp = await client.get(CUSTOMERS, params={"type": "group"}, headers=admin_headers)
    assert resp.json()["data"]["total"] == 0

    resp = await client.put(
        f"{CUSTOMERS}/{customer['id']}", json={"level": "B"}, headers=admin_headers
    )
    assert resp.json()["data"]["level"] == "B"

    resp = await client.delete(f"{CUSTOMERS}/{customer['id']}", headers=admin_headers)
    assert resp.json()["success"] is True
    resp = await client.get(CUSTOMERS, headers=admin_headers)
    assert resp.json()["data"]["total"] == 1


async def test_viewer_can_read_but_not_write(
    client: httpx.AsyncClient, admin_headers: dict[str, str], viewer_headers: dict[str, str]
) -> None:
    await client.post(FARMS, json={"name": "只读验证园"}, headers=admin_headers)

    resp = await client.get(FARMS, headers=viewer_headers)
    assert resp.json()["success"] is True
    assert resp.json()["data"]["total"] == 1

    resp = await client.post(FARMS, json={"name": "只读越权园"}, headers=viewer_headers)
    assert resp.status_code == 403


async def test_list_pagination(client: httpx.AsyncClient, admin_headers: dict[str, str]) -> None:
    for index in range(3):
        await client.post(FARMS, json={"name": f"果园{index}"}, headers=admin_headers)

    resp = await client.get(FARMS, params={"page": 2, "page_size": 2}, headers=admin_headers)
    data = resp.json()["data"]
    assert data["total"] == 3
    assert data["page"] == 2
    assert data["page_size"] == 2
    assert len(data["list"]) == 1


async def test_update_null_returns_validation_code(
    client: httpx.AsyncClient, admin_headers: dict[str, str]
) -> None:
    farm = (await client.post(FARMS, json={"name": "不能置空"}, headers=admin_headers)).json()[
        "data"
    ]

    resp = await client.put(f"{FARMS}/{farm['id']}", json={"name": None}, headers=admin_headers)
    assert resp.json()["code"] == VALIDATION_ERROR
