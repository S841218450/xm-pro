"""采集器注册表：code → CollectorSpec。启动期校验唯一性，避免覆盖。"""

from __future__ import annotations

from .base import CollectorSpec

_REGISTRY: dict[str, CollectorSpec] = {}


def register(spec: CollectorSpec) -> CollectorSpec:
    if spec.code in _REGISTRY:
        raise RuntimeError(f"采集器 code 重复注册：{spec.code}")
    _REGISTRY[spec.code] = spec
    return spec


def get_collector(code: str) -> CollectorSpec | None:
    _ensure_loaded()
    return _REGISTRY.get(code)


def list_collectors(*, enabled_only: bool = True) -> list[CollectorSpec]:
    _ensure_loaded()
    specs = sorted(_REGISTRY.values(), key=lambda s: s.code)
    return [s for s in specs if s.enabled] if enabled_only else specs


def _ensure_loaded() -> None:
    """惰性加载内置采集器（避免 import 期副作用与循环依赖）。"""
    if _REGISTRY:
        return
    from . import builtin  # noqa: F401  导入即注册
