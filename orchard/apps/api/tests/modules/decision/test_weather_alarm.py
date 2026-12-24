"""气象预警：全量 JSON 解析、区县前缀裁剪、详情链接与单页语义。"""

import shutil
from pathlib import Path

import pytest

from app.modules.decision.collectors import get_collector_impl
from app.modules.decision.collectors.weather.collector import WeatherAlarmCollector
from app.modules.decision.execution.js_parser import NodeParser

pytestmark = pytest.mark.asyncio
REPO_ROOT = Path(__file__).resolve().parents[6]
FIXTURE = REPO_ROOT / "packages/extractor/fixtures/weather_alarm.js"
ALARM_URL = "http://product.weather.com.cn/alarm/grepalarm_cn.php"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="未安装 node")


def test_registry_has_impl() -> None:
    assert isinstance(get_collector_impl("weather_alarm"), WeatherAlarmCollector)


@needs_node
async def test_parse_alarm_rows() -> None:
    items = await NodeParser().parse(
        parser_key="weather_alarm", html=FIXTURE.read_text(encoding="utf-8"), url=ALARM_URL
    )

    assert len(items) == 3
    first = items[0]
    assert first.extra["region"] == "桂林市全州县"  # 省级前缀裁掉，保留「市+区县」
    assert first.extra["alarm_type"] == "大风"
    assert first.extra["level"] == "蓝色"
    assert first.extra["detail_url"] == (
        "https://www.weather.com.cn/alarm/newalarmcontent.shtml?file="
        "101300508-20261214085100-0501.html"
    )
    # alertid 里的 08:51:32 是北京时间 → UTC 00:51:32
    assert first.published_at is not None
    assert first.published_at.hour == 0 and first.published_at.day == 14


@needs_node
async def test_parse_keeps_multi_level_area() -> None:
    """自治州/多级地名不硬裁：只去省级前缀，避免「全州县」这类含「州」的地名被误伤。"""
    html = (
        'var alarminfo={"count":"1","data":[["广西壮族自治区桂林市全州县",'
        '"101300508-1.html","1","1","45032441600000_20261214085132",'
        '"45032441600000_20261214085132","广西壮族自治区桂林市全州县发布暴雨橙色预警信号"]]};'
    )
    items = await NodeParser().parse(parser_key="weather_alarm", html=html, url=ALARM_URL)

    assert items[0].extra["region"] == "桂林市全州县"
    assert items[0].extra["alarm_type"] == "暴雨"
    assert items[0].extra["level"] == "橙色"


@needs_node
async def test_non_json_returns_empty() -> None:
    items = await NodeParser().parse(
        parser_key="weather_alarm", html="<html>blocked</html>", url=ALARM_URL
    )

    assert items == []


async def test_single_target_with_referer() -> None:
    collector = WeatherAlarmCollector()

    targets = await collector.build_targets(keyword="青秀区", page_cursor=1, params={})

    assert len(targets) == 1
    assert targets[0].url == ALARM_URL
    assert targets[0].headers["Referer"] == "http://www.weather.com.cn/"
    assert await collector.build_targets(keyword="*", page_cursor=2, params={}) == []
    assert collector.has_next(page_cursor=1, page_item_count=848, new_item_count=2) is False
