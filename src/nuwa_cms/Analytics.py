"""Describe the Umami visit counter of a website."""

from dataclasses import dataclass
from html import escape

from .ScriptLibrary import ScriptLibrary


@dataclass(frozen=True)
class Analytics:
    endpoint: str
    websiteID: str
    domain: str
    recordsSessions: bool = False
    excludesQuery: bool = False

    @property
    def source(self):
        """Return the loader that the website publishes beside its other scripts."""
        return ScriptLibrary.read('AnalyticsLoader.js')

    @property
    def attributes(self):
        return {
            'data-domain': self.domain,
            'data-endpoint': self.endpoint,
            'data-website-id': self.websiteID,
            'data-scripts': 'script.js recorder.js' if self.recordsSessions else 'script.js',
            'data-excludes-query': str(self.excludesQuery).lower(),
        }

    def tag(self, src):
        attributes = ''.join(f' {name}="{escape(value, quote=True)}"' for name, value in self.attributes.items())

        return f'<script src="{escape(src, quote=True)}" defer{attributes}></script>'
