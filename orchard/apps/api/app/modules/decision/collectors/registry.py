"""采集器注册表：code → CollectorSpec。启动期校验唯一性，避免覆盖。"""

from __future__ import annotations

from .base import TARGET_KIND_LABELS, Collector, CollectorSpec, TargetKind

_REGISTRY: dict[str, CollectorSpec] = {}
_IMPLS: dict[str, Collector] = {}
# 显式加载标志：不能用「注册表非空」判断，否则先导入某个采集器包后
# 其余包永远不会被加载（会静默只剩一个采集器）。
_LOADED = False


def register(spec: CollectorSpec) -> CollectorSpec:
    if spec.code in _REGISTRY:
        raise RuntimeError(f"采集器 code 重复注册：{spec.code}")
    # 启动期校验业务基调取值合法（决策 2026-12-22 §3.2）
    if spec.target_kind not in TARGET_KIND_LABELS:
        raise RuntimeError(f"采集器 {spec.code} 的 target_kind 非法：{spec.target_kind}")
    _REGISTRY[spec.code] = spec
    return spec


def target_kind_options() -> list[tuple[str, str]]:
    """业务基调选项（供前端分组渲染，取代前端硬编码 TARGET_OPTIONS）。"""
    return [(kind.value, TARGET_KIND_LABELS[kind]) for kind in TargetKind]


def get_collector(code: str) -> CollectorSpec | None:
    _ensure_loaded()
    return _REGISTRY.get(code)


def register_impl(collector: Collector) -> Collector:
    """注册采集器实现（与 spec 分开：能力声明可以先行，实现随批次到位）。"""
    code = collector.spec.code
    if code in _IMPLS:
        raise RuntimeError(f"采集器实现重复注册：{code}")
    _IMPLS[code] = collector
    return collector


def get_collector_impl(code: str) -> Collector | None:
    _ensure_loaded()
    return _IMPLS.get(code)


def list_collectors(*, enabled_only: bool = True) -> list[CollectorSpec]:
    _ensure_loaded()
    specs = sorted(_REGISTRY.values(), key=lambda s: s.code)
    return [s for s in specs if s.enabled] if enabled_only else specs


def _ensure_loaded() -> None:
    """惰性加载各采集器包（一采集器一目录，导入即注册 spec）。"""
    global _LOADED
    if _LOADED:
        return
    _LOADED = True
    from . import (  # noqa: F401
        agri_info,
        bilibili,
        caas_news,
        fert_news,
        gov,
        hui_nong,
        jd,
        moa_gov,
        moa_index,
        mofcom_local,
        pfsc,
        stats_agri_input,
        weather,
    )
