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

    @property
    def slug(self):
        slug = str(self.metadata['slug'])
        if not self.SLUG.fullmatch(slug):
            raise ValueError(f'{self.path}: invalid slug')

        return slug

    @property
    def status(self):
        return PublicationStatus[self.metadata['status'].upper()]

    @property
    def isVisible(self):
        return self.metadata.get('draft') is not True

    @property
    def isPublished(self):
        return self.isVisible and self.status == PublicationStatus.PUBLISHED

    @property
    def route(self):
        return f'blog/{self.slug}/'

    @property
    def publishedDate(self):
        value = self.metadata['date']
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value

        return date.fromisoformat(value)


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
