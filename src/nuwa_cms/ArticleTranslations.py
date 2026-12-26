"""Check that every language publishes the same articles."""


class ArticleTranslations:
    """Compares each translation with its source article, matched by file name.

    The words differ between languages. The shared fields decide where and when an article appears, so they agree.
    """

    SHARED_FIELDS = ('slug', 'date', 'status', 'draft', 'categories', 'featured', 'featured_order')

    @staticmethod
    def _readArticles(catalog):
        return {article.path.relative_to(catalog.directory).as_posix(): article for article in catalog.readArticles()}

    def __init__(self, catalogs, sourceLocale, *, siteFields=()):
        self.catalogs = catalogs
        self.sourceLocale = sourceLocale
        self.fields = self.SHARED_FIELDS + tuple(siteFields)

    def _compareLocale(self, sources, translations, localeKey):
        for name, source in sources.items():
            translation = translations.get(name)
            if translation is None:
                yield f'{name}: missing {localeKey} translation'
                continue

            for field in self.fields:
                if source.metadata.get(field) != translation.metadata.get(field):
                    yield f'{localeKey}/{name}: {field} differs from {self.sourceLocale}'

        for name in translations.keys() - sources.keys():
            yield f'{localeKey}/{name}: no source article'

    def validate(self):
        """Raise one error that lists every difference. Return the number of source articles."""
        articles = {localeKey: self._readArticles(catalog) for localeKey, catalog in self.catalogs.items()}
        sources = articles.pop(self.sourceLocale)

        differences = [difference for localeKey, translations in articles.items()
                       for difference in self._compareLocale(sources, translations, localeKey)]
        if differences:
            raise ValueError('Translations differ:\n' + '\n'.join(f' - {difference}' for difference in differences))

        return len(sources)
