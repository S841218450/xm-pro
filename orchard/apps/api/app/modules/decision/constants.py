"""采集任务类型常量：HTTP 采集与浏览器采集分流到不同 worker。"""

from __future__ import annotations

COLLECT_TYPE = "collect"
BROWSER_COLLECT_TYPE = "collect_browser"
COLLECT_JOB_TYPES = (COLLECT_TYPE, BROWSER_COLLECT_TYPE)

# ASR 二期：转写 job 独立队列类型（与 collect 分流）
TRANSCRIBE_TYPE = "transcribe"


def collect_job_type(collector_type: str) -> str:
    """按采集器类型选 job_run.type：BROWSER_DETAIL 入 browser 队列。"""
    return BROWSER_COLLECT_TYPE if collector_type == "browser_detail" else COLLECT_TYPE
