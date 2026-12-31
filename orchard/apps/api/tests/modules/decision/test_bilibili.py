"""批次 A1：B 站 WBI 搜索采集器——WBI 签名、sign 钩子与搜索 JSON 解析。"""

import hashlib
import json
import shutil
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest

from app.modules.decision.collectors import FetchTarget, get_collector, get_collector_impl
from app.modules.decision.collectors.base import TargetKind
from app.modules.decision.collectors.bilibili.collector import BilibiliSearchCollector
from app.modules.decision.collectors.bilibili.wbi import (
    WbiKeyStore,
    extract_wbi_keys,
    mixin_key,
    sign_params,
    sign_url,
)
from app.modules.decision.execution.js_parser import NodeParser
from app.modules.decision.execution.request import prepare_target

pytestmark = pytest.mark.asyncio
REPO_ROOT = Path(__file__).resolve().parents[6]
FIXTURE = REPO_ROOT / "packages/extractor/fixtures/bilibili_search.json"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="未安装 node")

IMG_KEY = "7cd084941338484aae1ad9425b84077c"
SUB_KEY = "4932caff0ff746eab6f01bf08b70ac45"
MIXIN = "ea1db124af3c7062474693fa704f4ff8"
NAV_BODY = json.dumps(
    {
        "code": -101,
        "message": "账号未登录",
        "data": {
            "isLogin": False,
            "wbi_img": {
                "img_url": f"https://i0.hdslb.com/bfs/wbi/{IMG_KEY}.png",
                "sub_url": f"https://i0.hdslb.com/bfs/wbi/{SUB_KEY}.png",
            },
        },
    }
)


class _NavFetcher:
    def __init__(self) -> None:
        self.calls = 0

    async def fetch(self, target: FetchTarget) -> str:
        assert "web-interface/nav" in target.url
        self.calls += 1
        return NAV_BODY


def test_mixin_key_matches_known_vector() -> None:
    assert mixin_key(IMG_KEY, SUB_KEY) == MIXIN


def test_sign_params_adds_wts_and_w_rid() -> None:
    signed = sign_params({"keyword": "沃柑", "page": 1}, MIXIN, wts=1700000000)

    assert signed["wts"] == "1700000000"
    assert signed["keyword"] == "沃柑"
    without_rid = {key: value for key, value in signed.items() if key != "w_rid"}
    query = urlencode(sorted(without_rid.items()))
    assert signed["w_rid"] == hashlib.md5((query + MIXIN).encode()).hexdigest()


def test_sign_url_keeps_query_and_signs() -> None:
    signed = sign_url(
        "https://api.bilibili.com/x/web-interface/wbi/search/type?keyword=沃柑&page=2",
        MIXIN,
        wts=1700000000,
    )
    query = parse_qs(urlsplit(signed).query)

    assert query["keyword"] == ["沃柑"]
    assert query["page"] == ["2"]
    assert query["wts"] == ["1700000000"]
    assert len(query["w_rid"][0]) == 32


def test_extract_wbi_keys_from_unlogged_nav() -> None:
    assert extract_wbi_keys(NAV_BODY) == (IMG_KEY, SUB_KEY)


async def test_build_targets_and_sign_hook_with_cached_keys() -> None:
    collector = BilibiliSearchCollector()
    fetcher = _NavFetcher()

    targets = await collector.build_targets(keyword="沃柑", page_cursor="2", params={})
    assert len(targets) == 1
    target = targets[0]
    query = parse_qs(urlsplit(target.url).query)
    assert query["search_type"] == ["video"]
    assert query["keyword"] == ["沃柑"]
    assert query["page"] == ["2"]
    assert target.sign is not None
    assert target.headers["Referer"] == "https://search.bilibili.com/"

    signed = await prepare_target(target, fetcher)
    signed_query = parse_qs(urlsplit(signed.url).query)
    assert signed_query["wts"][0].isdigit()
    assert len(signed_query["w_rid"][0]) == 32
    assert signed.sign is None
    assert fetcher.calls == 1

    again = await prepare_target(targets[0], fetcher)
    assert parse_qs(urlsplit(again.url).query)["w_rid"][0]
    assert fetcher.calls == 1  # nav 密钥按 TTL 缓存，不重复取


async def test_key_store_ttl_zero_refetches() -> None:
    store = WbiKeyStore(ttl_seconds=0)
    fetcher = _NavFetcher()
    await store.key(fetcher, {})
    await store.key(fetcher, {})
    assert fetcher.calls == 2


@needs_node
async def test_parse_search_fixture_strips_highlight_and_maps_fields() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    items = await NodeParser().parse(
        parser_key="bilibili_search", html=html, url="https://api.bilibili.com/x/web-interface/wbi/search/type"
    )

    assert len(items) == 3
    first = items[0]
    assert "<em" not in first.title
    assert "沃柑" in first.title
    assert first.source_url == "https://www.bilibili.com/video/BV1AYC3zaEBt"
    assert first.author == "世界探索站"
    assert first.published_at is not None
    assert first.source_name == "哔哩哔哩"
    assert first.extra["bvid"] == "BV1AYC3zaEBt"
    assert isinstance(first.extra["play"], int) and first.extra["play"] > 0
    assert first.summary is not None and len(first.summary) <= 300


async def test_bad_json_or_nonzero_code_returns_empty() -> None:
    parser = NodeParser()
    assert await parser.parse(parser_key="bilibili_search", html="not-json", url="u") == []
    assert (
        await parser.parse(
            parser_key="bilibili_search",
            html=json.dumps({"code": -412, "message": "risk control"}),
            url="u",
        )
        == []
    )


def test_registry_registers_knowledge_collector() -> None:
    assert isinstance(get_collector_impl("bilibili_search"), BilibiliSearchCollector)
    spec = get_collector("bilibili_search")
    assert spec is not None and spec.target_kind is TargetKind.KNOWLEDGE
