"""media 模块 ORM：公共媒体资产（用户照片/导入文件），与采集快照 file_asset 分离。"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.snowflake import SnowflakeModule
from app.db.base import Base, IdTimestampMixin

MEDIA_STORAGES = ("local", "cos")
MEDIA_STATUSES = ("temp", "bound")


class MediaAsset(Base, IdTimestampMixin):
    """媒体资产：临时态 24h 未绑定即清理；绑定后随业务记录长期保留。"""

    __tablename__ = "media_asset"
    __snowflake_module__ = SnowflakeModule.MEDIA_ASSET

    farm_id: Mapped[str | None] = mapped_column(ForeignKey("farm.id"), index=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    storage: Mapped[str] = mapped_column(String(16), default="local")
    object_key: Mapped[str] = mapped_column(String(512))
    url: Mapped[str | None] = mapped_column(String(1024))
    content_type: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    hash: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(16), default="temp", index=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    uploaded_by: Mapped[str | None] = mapped_column(ForeignKey("sys_user.id"), index=True)
    ref_type: Mapped[str | None] = mapped_column(String(32), index=True)
    ref_id: Mapped[str | None] = mapped_column(String(32), index=True)
