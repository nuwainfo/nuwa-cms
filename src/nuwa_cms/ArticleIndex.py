"""Select and order articles independently of the rendering layer."""


class ArticleIndex:
    def __init__(self, items, *, articleOf=lambda item: item):
        self._articleOf = articleOf
        self._items = tuple(item for item in items if articleOf(item).isVisible)

    def _recentKey(self, item):
        article = self._articleOf(item)

        return article.publishedDate, article.slug

    def _featuredKey(self, item):
        article = self._articleOf(item)

        return article.featuredOrder, -article.publishedDate.toordinal(), article.slug

    def _featuredFirstKey(self, item):
        article = self._articleOf(item)

        return article.isFeatured, article.publishedDate

    @property
    def recent(self):
        return sorted(self._items, key=self._recentKey, reverse=True)

    @property
    def featured(self):
        items = (item for item in self._items if self._articleOf(item).isFeatured)

        return sorted(items, key=self._featuredKey)

    @property
    def featuredFirst(self):
        return sorted(self._items, key=self._featuredFirstKey, reverse=True)

    def inCategory(self, category):
        return [item for item in self.recent if category in self._articleOf(item).categories]

    def withTag(self, tag):
        return [item for item in self.recent if tag in self._articleOf(item).tags]
