"""日志初始化：控制台 + 按天分目录文件，7 天一批压缩归档。

输出与记录方式：
- 控制台（始终）：loguru 统一格式 `时间 | 级别 | request_id | 模块:函数:行 - 消息`，
  并接管标准库 logging（含 uvicorn）输出；
- 文件（LOG_TO_FILE=true）：双 sink 按天切分，路径 `logs/YYYY/M/M-D_all.log`
  （INFO+）与 `M-D_err.log`（仅 ERROR+），跨天自动切换新文件；
- 压缩归档：每 7 天为一个批次（对齐 LOG_BATCH_EPOCH），批次结束把该批次的
  _all/_err 文件打包到 `logs/archive/YYYYMMDD-YYYYMMDD.zip` 并删除原文件；
  启动时补压缩错过的批次，进程重启不漏；
- 相对 log_dir 锚定到 apps/api 根目录，不受进程启动 cwd 影响。
"""

import inspect
import logging
import sys
import zipfile
from datetime import date, timedelta
from logging import LogRecord
from pathlib import Path
from typing import Any, TextIO

from loguru import logger

from app.core.http.context import request_id_var

_LOG_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
    "<level>{level: <7}</level> | "
    "<cyan>{extra[request_id]}</cyan> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
    "<level>{message}</level>"
)

# 相对 log_dir 的锚点：app/core/logging.py → parents[2] = apps/api 根
_LOG_DIR_ANCHOR = Path(__file__).resolve().parents[2]

# 批次对齐基准与批长：批次 = [epoch + 7k, epoch + 7k + 6]
_BATCH_EPOCH = date(2026, 1, 1)
_BATCH_DAYS = 7


def _day_file(base: Path, day: date, suffix: str) -> Path:
    """某天的日志文件路径：base/YYYY/M/M-D_{suffix}.log（月/日不补零）。"""
    return base / str(day.year) / str(day.month) / f"{day.month}-{day.day}_{suffix}.log"


def _parse_day(path: Path, base: Path) -> date | None:
    """从相对路径 `YYYY/M/M-D_all.log` 解析日期；解析失败返回 None。"""
    try:
        rel = path.relative_to(base)
        year, name = rel.parts[0], path.stem  # stem 形如 "11-19_all"
        m_d, _, suffix = name.partition("_")
        month_s, day_s = m_d.split("-")
        if suffix not in ("all", "err"):
            return None
        return date(int(year), int(month_s), int(day_s))
    except (ValueError, IndexError):
        return None


def _batch_start(day: date) -> date:
    """day 所在批次的起始日。"""
    offset = (day - _BATCH_EPOCH).days // _BATCH_DAYS * _BATCH_DAYS
    return _BATCH_EPOCH + timedelta(days=offset)


class DailyFileSink:
    """按天切换文件的 loguru sink；all 后缀负责触发批次压缩。"""

    def __init__(self, base: Path, suffix: str) -> None:
        self._base = base
        self._suffix = suffix
        self._day: date | None = None
        self._file: TextIO | None = None
        if suffix == "all":
            self._compress_completed_batches(today=date.today())

    def write(self, message: Any) -> None:
        """loguru 每条日志回调：跨天切文件，批次结束触发压缩。"""
        day = message.record["time"].date()
        if day != self._day:
            self._close()
            if self._day is not None and self._suffix == "all":
                self._compress_batch_if_finished(self._day, today=day)
            self._day = day
            path = _day_file(self._base, day, self._suffix)
            path.parent.mkdir(parents=True, exist_ok=True)
            self._file = path.open("a", encoding="utf-8")
        assert self._file is not None  # 上一分支必已打开
        self._file.write(str(message))
        self._file.flush()

    def _close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    def _compress_batch_if_finished(self, day: date, today: date) -> None:
        """day 恰好是某批次末日且已成过去时，压缩该批次。"""
        start = _batch_start(day)
        if day == start + timedelta(days=_BATCH_DAYS - 1) and day < today:
            self._compress_batch(start, day)

    def _compress_completed_batches(self, today: date) -> None:
        """启动补偿：把今天之前所有完整批次压缩归档（幂等，zip 已存在即跳过）。"""
        existing = [
            d
            for p in self._base.rglob("*.log")
            if p.is_file() and (d := _parse_day(p, self._base)) is not None
        ]
        if not existing:
            return
        start = _batch_start(min(existing))
        while start + timedelta(days=_BATCH_DAYS - 1) < today:
            self._compress_batch(start, start + timedelta(days=_BATCH_DAYS - 1))
            start += timedelta(days=_BATCH_DAYS)

    def _compress_batch(self, start: date, end: date) -> None:
        """打包一个批次的 _all/_err 文件到 archive/ 并删除原文件与空目录。"""
        files = [
            f
            for suffix in ("all", "err")
            for day in (start + timedelta(days=i) for i in range(_BATCH_DAYS))
            if (f := _day_file(self._base, day, suffix)).exists()
        ]
        if not files:
            return
        archive_dir = self._base / "archive"
        archive = archive_dir / f"{start:%Y%m%d}-{end:%Y%m%d}.zip"
        if not archive.exists():
            archive_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
                for f in files:
                    zf.write(f, f.relative_to(self._base))
        for f in files:
            f.unlink()
            try:
                f.parent.rmdir()  # 只在空时成功；非空说明同月还有未压缩文件
            except OSError:
                pass


def _setup_file_sinks(base: Path, level: str) -> None:
    """双文件 sink：_all 记 INFO+，_err 只记 ERROR+；文件内容不带颜色码。"""
    logger.add(
        DailyFileSink(base, "all"), level=level.upper(), format=_LOG_FORMAT, colorize=False
    )
    logger.add(DailyFileSink(base, "err"), level="ERROR", format=_LOG_FORMAT, colorize=False)


class InterceptHandler(logging.Handler):
    """把标准库 logging 的日志转发给 loguru，统一格式与请求 ID。"""

    def emit(self, record: LogRecord) -> None:
        try:
            level: str | int = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        # 回溯到真实的调用位置，避免日志全部记成 logging/__init__.py
        frame, depth = inspect.currentframe(), 0
        while frame and (depth == 0 or frame.f_code.co_filename == logging.__file__):
            frame = frame.f_back
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).bind(
            request_id=request_id_var.get()
        ).log(level, record.getMessage())


def setup_logging(level: str = "INFO", log_to_file: bool = False, log_dir: str = "logs") -> None:
    """初始化 loguru，并接管标准库 logging（含 uvicorn）的输出。"""
    logger.remove()
    # 给每条日志一个默认 request_id，避免 format 取 extra 键时 KeyError
    logger.configure(extra={"request_id": "-"})
    # diagnose=False：异常栈不输出变量值，避免把敏感数据打进日志
    logger.add(sys.stdout, level=level.upper(), format=_LOG_FORMAT, backtrace=True, diagnose=False)

    if log_to_file:
        base = Path(log_dir)
        base = base if base.is_absolute() else _LOG_DIR_ANCHOR / base
        _setup_file_sinks(base, level)

    logging.basicConfig(handlers=[InterceptHandler()], level=logging.INFO, force=True)

    # uvicorn 自带 handler 改为向 root 传播，交给 InterceptHandler 统一输出
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        std_logger = logging.getLogger(name)
        std_logger.handlers = []
        std_logger.propagate = True
    # uvicorn access 日志与请求中间件的访问日志重复，抬到 WARNING
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
