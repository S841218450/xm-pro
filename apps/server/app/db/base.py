"""Declarative base。表名单数 snake_case；每表 id/created_at/updated_at（建表时落地）。"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
