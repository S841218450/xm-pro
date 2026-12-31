"""C7 参数 UI 元数据：CollectorSpec.param_ui 随能力清单下发，前端据此渲染。"""

from app.modules.decision.collectors import get_collector
from app.modules.decision.service._common import collector_out


def test_param_ui_is_served_in_collector_catalog() -> None:
    out = collector_out(get_collector("mofcom_local"))

    assert out.param_ui["node_id"]["label"] == "地方监测栏目节点"
    assert "page_size" in out.param_ui and "max_pages" in out.param_ui
    assert out.model_dump()["param_ui"]["node_id"]["label"] == "地方监测栏目节点"


def test_collector_without_param_ui_returns_empty_map() -> None:
    out = collector_out(get_collector("bilibili_search"))
    assert out.param_ui == {}


def test_capability_tags_are_served() -> None:
    jd = collector_out(get_collector("jd_detail"))
    assert jd.requires_browser is True and jd.requires_credential is True
    plain = collector_out(get_collector("bilibili_search"))
    assert plain.requires_browser is False and plain.requires_credential is False


def test_job_interval_defaults_to_zero() -> None:
    assert collector_out(get_collector("bilibili_search")).job_interval_seconds == 0


def test_remaining_collectors_have_chinese_labels() -> None:
    out = collector_out(get_collector("agri_info"))
    assert out.param_ui["list_url"]["label"] == "最新资讯栏目"
    jd = collector_out(get_collector("jd_detail"))
    assert jd.param_ui["goods_ids"]["label"] == "商品 goods_id 列表"
