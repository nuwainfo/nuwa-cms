"""Article identity, editorial state and filesystem discovery."""

from dataclasses import dataclass
from datetime import date, datetime
from enum import IntEnum
from pathlib import Path
import re

from .MarkdownDocument import MarkdownDocument


class PublicationStatus(IntEnum):
    REVIEW = 1
    PUBLISHED = 2


@dataclass(frozen=True)
class Article(MarkdownDocument):
    SLUG = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')

    @classmethod
    def read(cls, path: Path):
        article = super().read(path)
        article._validate()

        return article

    def _requireText(self, field):
        value = self.metadata.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f'{self.path}: {field} must be non-empty text')

        return value

    @property
    def slug(self):
        slug = self._requireText('slug')
        if not self.SLUG.fullmatch(slug):
            raise ValueError(f'{self.path}: invalid slug')

        return slug

    @property
    def status(self):
        name = self._requireText('status')
        if name not in tuple(status.name.lower() for status in PublicationStatus):
            raise ValueError(f'{self.path}: status must be review or published')

        return PublicationStatus[name.upper()]

    @property
    def isVisible(self):
        return not self.metadata.get('draft', False)

    @property
    def isPublished(self):
        return self.isVisible and self.status == PublicationStatus.PUBLISHED

    @property
    def route(self):
        return f'blog/{self.slug}/'

    @property
    def publishedDate(self):
        value = self.metadata.get('date')
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value

        if not isinstance(value, str):
            raise ValueError(f'{self.path}: invalid date')
        try:
            return date.fromisoformat(value)
        except ValueError as error:
            raise ValueError(f'{self.path}: invalid date: {value}') from error

    def _validate(self):
        self._requireText('title')
        self._requireText('description')

        self.slug
        self.status
        self.publishedDate

        if not isinstance(self.metadata.get('draft', False), bool):
            raise ValueError(f'{self.path}: draft must be boolean')


class ArticleCatalog:
    def __init__(self, directory: Path, validate=None, *, recursive=True):
        self.directory = directory
        self.validate = validate
        self.recursive = recursive

    def readArticles(self):
        paths = self.directory.rglob('*.md') if self.recursive else self.directory.glob('*.md')

        for path in sorted(paths):
            article = Article.read(path)
            if self.validate is not None:
                self.validate(article)

            yield article

    def visibleArticles(self):
        return (article for article in self.readArticles() if article.isVisible)
