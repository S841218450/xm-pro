"""采集器能力声明测试：注册、参数/字段校验、风控只能调保守、关键词限额。"""

import importlib
from pathlib import Path

import pytest

from app.core.http.error_codes import (
    COLLECT_COLLECTOR_NOT_FOUND,
    COLLECT_FIELD_INVALID,
    COLLECT_PARAM_INVALID,
    COLLECT_RISK_TOO_AGGRESSIVE,
)
from app.core.http.exceptions import BizError
from app.modules.decision.collectors import get_collector, list_collectors, validate_subtask


def _code(exc_info: pytest.ExceptionInfo[BizError]) -> int:
    return exc_info.value.code


def test_each_collector_owns_a_package() -> None:
    """一采集器一目录：每个子包里必须有 spec.py，且其 SPEC 已注册。"""
    root = Path(__file__).resolve().parents[3] / "app" / "modules" / "decision" / "collectors"
    packages = sorted(
        p.name
        for p in root.iterdir()
        if p.is_dir() and not p.name.startswith("__") and (p / "spec.py").is_file()
    )

    assert packages == [
        "agri_info",
        "bilibili",
        "caas_news",
        "fert_news",
        "gov",
        "hui_nong",
        "jd",
        "moa_gov",
        "moa_index",
        "mofcom_local",
        "pfsc",
        "stats_agri_input",
        "weather",
    ]
    specs = {spec.code for spec in list_collectors(enabled_only=False)}
    for name in packages:
        module = importlib.import_module(f"app.modules.decision.collectors.{name}.spec")
        assert module.SPEC.code in specs


def test_enabled_collectors_registered() -> None:
    codes = [spec.code for spec in list_collectors()]

    # 只有已实现的采集器可建计划
    assert codes == [
        "agri_info",
        "bilibili_reply",
        "bilibili_search",
        "caas_news",
        "fert_news",
        "gx_gov",
        "hui_nong",
        "moa_gov",
        "moa_index",
        "mofcom_local",
        "stats_agri_input",
        "weather_alarm",
    ]
    for code in ("jd_detail", "pfsc_meta"):
        assert get_collector(code) is not None  # 能力声明保留，默认停用


def test_validate_returns_pacing_and_cap() -> None:
    config = validate_subtask(
        collector_code="hui_nong",
        params={"list_urls": ["https://www.cnhnb.com/hangqing/cdlist-0-0-0-0-0-1/"]},
        fields=["region", "variety", "price", "unit", "sample_date", "source_url"],
        keywords=["沃柑"],
    )

    assert config.risk_level == "medium"
    assert config.pacing.key_pause_min_seconds == 15
    assert config.daily_item_cap == 500


def test_unknown_collector_rejected() -> None:
    with pytest.raises(BizError) as exc:
        validate_subtask(
            collector_code="nope", params={}, fields=["title"], keywords=["x"]
        )

    assert _code(exc) == COLLECT_COLLECTOR_NOT_FOUND


def test_disabled_collector_rejected() -> None:
    with pytest.raises(BizError) as exc:
        validate_subtask(
            collector_code="pfsc_meta",
            params={},
            fields=["title"],
            keywords=["预警"],
        )

    assert _code(exc) == COLLECT_COLLECTOR_NOT_FOUND


def test_invalid_param_rejected() -> None:
    with pytest.raises(BizError) as exc:
        validate_subtask(
            collector_code="gx_gov",
            params={"sites": ["http://a.gov.cn"], "page_size": 999},
            fields=["title", "source_url"],
            keywords=["补贴"],
        )

    assert _code(exc) == COLLECT_PARAM_INVALID


def test_unsupported_param_key_rejected() -> None:
    with pytest.raises(BizError) as exc:
        validate_subtask(
            collector_code="gx_gov",
            params={"sites": ["http://a.gov.cn"], "sort": "sales"},
            fields=["title", "source_url"],
            keywords=["补贴"],
        )

    assert _code(exc) == COLLECT_PARAM_INVALID


def test_missing_required_field_rejected() -> None:
    with pytest.raises(BizError) as exc:
        validate_subtask(
            collector_code="gx_gov",
            params={"sites": ["http://a.gov.cn"]},
            fields=["title"],  # 缺 source_url
            keywords=["补贴"],
        )

    assert _code(exc) == COLLECT_FIELD_INVALID


def test_unknown_field_rejected() -> None:
    with pytest.raises(BizError) as exc:
        validate_subtask(
            collector_code="gx_gov",
            params={"sites": ["http://a.gov.cn"]},
            fields=["title", "source_url", "author"],
            keywords=["补贴"],
        )

    assert _code(exc) == COLLECT_FIELD_INVALID


def test_risk_override_cannot_be_aggressive() -> None:
    with pytest.raises(BizError) as exc:
        validate_subtask(
            collector_code="hui_nong",
            params={"list_urls": ["https://www.cnhnb.com/hangqing/cdlist-0-0-0-0-0-1/"]},
            fields=["region", "variety", "price", "unit", "sample_date", "source_url"],
            keywords=["沃柑"],
            risk_override={"key_pause_min_seconds": 1},  # 默认 15，调小 = 更激进
        )

    assert _code(exc) == COLLECT_RISK_TOO_AGGRESSIVE


def test_risk_override_more_conservative_ok() -> None:
    config = validate_subtask(
        collector_code="hui_nong",
        params={"list_urls": ["https://www.cnhnb.com/hangqing/cdlist-0-0-0-0-0-1/"]},
        fields=["region", "variety", "price", "unit", "sample_date", "source_url"],
        keywords=["沃柑"],
        risk_override={"key_pause_min_seconds": 60, "daily_runs": 3},
    )

    assert config.collector_code == "hui_nong"


def test_keyword_limit_for_http_list() -> None:
    with pytest.raises(BizError) as exc:
        validate_subtask(
            collector_code="gx_gov",
            params={"sites": ["http://nynct.gxzf.gov.cn"]},
            fields=["title", "source_url"],
            keywords=[str(i) for i in range(11)],  # HTTP 列表型上限 10
        )

    assert _code(exc) == COLLECT_PARAM_INVALID


def test_daily_item_cap_cannot_exceed_profile() -> None:
    with pytest.raises(BizError) as exc:
        validate_subtask(
            collector_code="hui_nong",
            params={"list_urls": ["https://www.cnhnb.com/hangqing/cdlist-0-0-0-0-0-1/"]},
            fields=["region", "variety", "price", "unit", "sample_date", "source_url"],
            keywords=["沃柑"],
            daily_item_cap=501,
        )

    assert _code(exc) == COLLECT_RISK_TOO_AGGRESSIVE


def test_list_collector_allows_empty_keywords() -> None:
    """列表型不填关键词 = 全量采集（关键词只做过滤，不是请求参数）。"""
    config = validate_subtask(
        collector_code="hui_nong",
        params={"list_urls": ["https://www.cnhnb.com/hangqing/cdlist-0-0-0-0-0-1/"]},
        fields=["region", "variety", "price", "unit", "sample_date", "source_url"],
        keywords=[],
    )

    assert config.collector_code == "hui_nong"


def test_disabled_collector_cannot_be_planned() -> None:
    """未实现/停用的采集器（jd/pfsc）不能建子任务，避免必然失败的 run。"""
    for code in ("jd_detail", "pfsc_meta"):
        with pytest.raises(BizError) as exc:
            validate_subtask(
                collector_code=code,
                params={},
                fields=[],
                keywords=[],
            )
        assert _code(exc) == COLLECT_COLLECTOR_NOT_FOUND
