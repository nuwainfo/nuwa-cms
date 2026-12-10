"""Renderer-independent site identity and locale routing."""

from dataclasses import dataclass
from urllib.parse import urljoin


@dataclass(frozen=True)
class LocaleConfig:
    key: str
    prefix: str
    language: str
    description: str

    @property
    def path(self):
        return f'/{self.prefix}/' if self.prefix else '/'


class SiteConfig:
    def __init__(self, siteName, siteURL, locales):
        self.siteName = siteName
        self.siteURL = siteURL
        self.locales = {}
        prefixes = set()

        for locale in locales:
            if locale.key in self.locales:
                raise ValueError(f'Duplicate locale key: {locale.key}')
            if locale.prefix in prefixes:
                raise ValueError(f'Duplicate locale prefix: {locale.prefix}')

            self.locales[locale.key] = locale
            prefixes.add(locale.prefix)

    def localizedURL(self, locale):
        return urljoin(self.siteURL, locale.path)
