from pydantic import BaseModel, Field


class PageParams(BaseModel):
    """通用分页查询参数。"""

    page: int = Field(default=1, ge=1, description="页码，从 1 开始")
    page_size: int = Field(default=20, ge=1, le=100, description="每页条数，上限 100")

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class PageData[T](BaseModel):
    """统一分页返回：{list, total, page, page_size}。"""

    list: list[T]
    total: int
    page: int
    page_size: int


def page_data[T](items: list[T], total: int, params: PageParams) -> PageData[T]:
    """按分页参数组装 PageData。"""
    return PageData[T](list=items, total=total, page=params.page, page_size=params.page_size)