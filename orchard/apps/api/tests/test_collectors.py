"""采集器能力声明测试：注册、参数/字段校验、风控只能调保守、关键词限额。"""

import importlib
from pathlib import Path

import pytest

from app.core.error_codes import (
    COLLECT_COLLECTOR_NOT_FOUND,
    COLLECT_FIELD_INVALID,
    COLLECT_PARAM_INVALID,
    COLLECT_RISK_TOO_AGGRESSIVE,
)
from app.core.exceptions import BizError
from app.modules.decision.collectors import get_collector, list_collectors, validate_subtask


def _code(exc_info: pytest.ExceptionInfo[BizError]) -> int:
    return exc_info.value.code


def test_each_collector_owns_a_package() -> None:
    """一采集器一目录：每个子包里必须有 spec.py，且其 SPEC 已注册。"""
    root = Path(__file__).resolve().parents[1] / "app" / "modules" / "decision" / "collectors"
    packages = sorted(
        p.name
        for p in root.iterdir()
        if p.is_dir() and not p.name.startswith("__") and (p / "spec.py").is_file()
    )

    assert packages == ["gov", "hui_nong", "jd", "pfsc", "weather"]
    specs = {spec.code for spec in list_collectors(enabled_only=False)}
    for name in packages:
        module = importlib.import_module(f"app.modules.decision.collectors.{name}.spec")
        assert module.SPEC.code in specs


def test_enabled_collectors_registered() -> None:
    codes = [spec.code for spec in list_collectors()]

    assert codes == ["gx_gov", "hui_nong", "jd_detail", "pfsc_meta"]
    assert get_collector("weather_alarm") is not None  # 存在但默认停用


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
            collector_code="weather_alarm",
            params={"regions": ["青秀区"]},
            fields=["region", "alarm_type", "published_at", "detail_url"],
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


def test_keyword_limit_by_collector_type() -> None:
    with pytest.raises(BizError) as exc:
        validate_subtask(
            collector_code="jd_detail",
            params={"goods_ids": ["100012043978"]},
            fields=["goods_name", "price", "sample_at", "source_url"],
            keywords=["a", "b", "c", "d"],  # 浏览器型上限 3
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


def test_search_collector_still_requires_keywords() -> None:
    with pytest.raises(BizError) as exc:
        validate_subtask(
            collector_code="jd_detail",
            params={"goods_ids": ["100012043978"]},
            fields=["goods_name", "price", "sample_at", "source_url"],
            keywords=[],
        )

    assert _code(exc) == COLLECT_PARAM_INVALID
