"""上传策略：按用途限制类型、大小与单次文件数，并做文件头魔数校验。"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.http.error_codes import VALIDATION_ERROR
from app.core.http.exceptions import BizError

XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
IMAGE_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
IMAGE_EXTENSIONS = frozenset({"jpg", "jpeg", "png", "webp"})
PDF_TYPE = "application/pdf"
CSV_TYPE = "text/csv"


@dataclass(frozen=True)
class MediaPolicy:
    """单用途策略：白名单类型/扩展名 + 单文件大小 + 单次文件数。"""

    content_types: frozenset[str]
    extensions: frozenset[str]
    max_bytes: int
    max_files: int
    ttl_hours: int | None = None


POLICIES: dict[str, MediaPolicy] = {
    "task_photo": MediaPolicy(IMAGE_TYPES, IMAGE_EXTENSIONS, 5 * 1024 * 1024, 3),
    "scouting_photo": MediaPolicy(IMAGE_TYPES, IMAGE_EXTENSIONS, 5 * 1024 * 1024, 9),
    "import_file": MediaPolicy(
        frozenset({PDF_TYPE, XLSX_TYPE, CSV_TYPE}), frozenset({"pdf", "xlsx", "csv"}),
        20 * 1024 * 1024, 5,
    ),
    "avatar": MediaPolicy(IMAGE_TYPES, IMAGE_EXTENSIONS, 2 * 1024 * 1024, 1),
}

# 声明类型 → 允许的文件头类型（csv 无魔数，靠扩展名与 NUL 检测）
_MAGIC_BY_TYPE: dict[str, str] = {
    "image/jpeg": "image/jpeg",
    "image/png": "image/png",
    "image/webp": "image/webp",
    PDF_TYPE: PDF_TYPE,
    XLSX_TYPE: "application/zip",
}
_MAGIC_BY_EXTENSION: dict[str, str] = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "pdf": PDF_TYPE,
    "xlsx": "application/zip",
}


def get_policy(name: str) -> MediaPolicy:
    """按用途取策略；未注册用途直接 1001。"""
    policy = POLICIES.get(name)
    if policy is None:
        raise BizError(VALIDATION_ERROR, f"不支持的上传用途：{name}")
    return policy


def sniff_content_type(data: bytes) -> str | None:
    """按文件头识别类型；无法识别返回 None（交给上层按扩展名判定）。"""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"%PDF"):
        return PDF_TYPE
    if data.startswith(b"PK\x03\x04"):
        return "application/zip"
    return None


def validate_file(
    policy: MediaPolicy, *, content_type: str, filename: str, data: bytes
) -> None:
    """校验声明类型、扩展名与文件头；不合法统一 1001。"""
    if content_type not in policy.content_types:
        raise BizError(VALIDATION_ERROR, f"不支持的文件类型：{content_type}")
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in policy.extensions:
        raise BizError(VALIDATION_ERROR, f"不支持的文件扩展名：{filename}")
    if len(data) > policy.max_bytes:
        raise BizError(VALIDATION_ERROR, f"文件超过大小上限：{filename}")
    if not data:
        raise BizError(VALIDATION_ERROR, f"文件内容为空：{filename}")
    if content_type == CSV_TYPE:
        if b"\x00" in data:
            raise BizError(VALIDATION_ERROR, f"CSV 含二进制内容：{filename}")
        return
    expected = _MAGIC_BY_TYPE.get(content_type) or _MAGIC_BY_EXTENSION.get(extension)
    if sniff_content_type(data) != expected:
        raise BizError(VALIDATION_ERROR, f"文件内容与类型不符：{filename}")
