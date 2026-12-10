"""Split ordered items into pages without defining their public routes."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Page:
    number: int
    items: tuple
    hasNext: bool


class Pagination:
    def __init__(self, items, pageSize):
        if isinstance(pageSize, bool) or not isinstance(pageSize, int) or pageSize < 1:
            raise ValueError('Page size must be a positive integer')

        self._items = tuple(items)
        self._pageSize = pageSize

    @property
    def pages(self):
        for offset in range(0, len(self._items), self._pageSize):
            end = offset + self._pageSize
            yield Page(offset // self._pageSize + 1, self._items[offset:end], end < len(self._items))
