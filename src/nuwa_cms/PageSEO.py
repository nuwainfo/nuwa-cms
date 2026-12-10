"""Render metadata from site routes without depending on a template engine."""

from html import escape
from urllib.parse import urljoin

from .RSS import RSSFeed


class PageSEO:
    @classmethod
    def _alternateLink(cls, language, url):
        return f'<link rel="alternate" hreflang="{escape(language, quote=True)}" href="{escape(url, quote=True)}">'

    @classmethod
    def _metaTag(cls, attribute, key, value):
        return f'<meta {attribute}="{key}" content="{escape(str(value), quote=True)}">'

    def __init__(self, config):
        self.config = config

    def pageURL(self, locale, route):
        return urljoin(self.config.localizedURL(locale), route)

    def alternateLinks(self, route, availableLocales, defaultLocale):
        links = []

        for locale in self.config.locales.values():
            if locale.key in availableLocales:
                links.append(self._alternateLink(locale.language, self.pageURL(locale, route)))

        if defaultLocale in availableLocales:
            locale = self.config.locales[defaultLocale]
            links.append(self._alternateLink('x-default', self.pageURL(locale, route)))

        return links

    def feedDiscovery(self, locale):
        url = self.pageURL(locale, RSSFeed.FILENAME)
        title = f'{self.config.siteName} RSS'

        return f'<link rel="alternate" type="application/rss+xml" title="{escape(title, quote=True)}" href="{escape(url, quote=True)}">'

    def socialTags(self, *, title, description, canonical, image, ogLocale, imageWidth, imageHeight, imageType):
        properties = {
            'og:title': title, 'og:description': description, 'og:url': canonical,
            'og:image': image, 'og:image:width': imageWidth, 'og:image:height': imageHeight,
            'og:image:type': imageType, 'og:locale': ogLocale,
        }
        names = {
            'twitter:card': 'summary_large_image', 'twitter:title': title,
            'twitter:description': description, 'twitter:image': image,
        }

        return [self._metaTag('property', key, value) for key, value in properties.items()] + [
            self._metaTag('name', key, value) for key, value in names.items()
        ]
