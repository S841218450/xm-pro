"""抓取前的统一准备：sign 钩子（WBI 等）只在 ``prepare_target`` 一处调用。

pipeline 与 probe 必须共用本入口——probe 若直连 fetcher，签名采集器会漏签。
"""

from __future__ import annotations

from dataclasses import replace
from typing import Protocol

from ..collectors import FetchTarget


class TargetFetcher(Protocol):
    async def fetch(self, target: FetchTarget) -> str: ...


async def prepare_target(target: FetchTarget, fetcher: TargetFetcher) -> FetchTarget:
    """调用 target.sign（若有）并返回最终 target；结果不再携带 sign，防重复/递归。"""
    signer = target.sign
    if signer is None:
        return target
    signed = await signer(target, fetcher)
    if not isinstance(signed, FetchTarget):
        raise TypeError("sign 钩子必须返回 FetchTarget")
    if signed.sign is not None:
        signed = replace(signed, sign=None)
    return signed
