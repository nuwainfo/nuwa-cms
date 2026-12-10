"""Renderer-independent site identity and locale routing."""

from dataclasses import dataclass
import re
from urllib.parse import urljoin


@dataclass(frozen=True)
class LocaleConfig:
    key: str
    prefix: str
    language: str
    description: str

    _SEGMENT = re.compile(r'[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*')

    def __post_init__(self):
        if not isinstance(self.key, str) or not self._SEGMENT.fullmatch(self.key):
            raise ValueError(f'Invalid locale key: {self.key!r}')
        if not isinstance(self.prefix, str) or (self.prefix and not self._SEGMENT.fullmatch(self.prefix)):
            raise ValueError(f'Invalid locale prefix: {self.prefix!r}')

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
