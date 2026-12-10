"""Convert published articles from each locale into RSS feeds."""

from pathlib import Path
from urllib.parse import urljoin

from .RSS import FeedEntry, RSSFeed


class SiteFeeds:
    def __init__(self, config, catalogForLocale):
        self.config = config
        self.catalogForLocale = catalogForLocale

    def write(self, site: Path):
        for locale in self.config.locales.values():
            baseURL = self.config.localizedURL(locale)
            feed = RSSFeed(self.config.siteName, baseURL, locale.description, locale.language)
            feed.write(site / locale.prefix, self._readEntries(locale, baseURL))

    def _readEntries(self, locale, baseURL):
        for article in self.catalogForLocale(locale.key).readArticles():
            if not article.isPublished:
                continue

            data = article.metadata
            yield FeedEntry(str(data['title']), urljoin(baseURL, article.route),
                            str(data['description']).strip(), article.publishedDate)
