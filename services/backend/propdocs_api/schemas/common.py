from typing import Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel, ConfigDict

from propdocs_core.config import SETTINGS

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class PageParams:
    """Shared ?page=&page_size= dependency with a hard cap to protect the database."""

    def __init__(
        self,
        page: int = Query(1, ge=1),
        page_size: int = Query(SETTINGS.DEFAULT_PAGE_SIZE, ge=1, le=SETTINGS.MAX_PAGE_SIZE),
    ) -> None:
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class Orm(BaseModel):
    model_config = ConfigDict(from_attributes=True)
