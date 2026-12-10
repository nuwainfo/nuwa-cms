"""Site-specific rendering and publication hooks."""

from abc import ABC, abstractmethod

from .BuildDirectory import BuildDirectory


class Renderer(ABC):
    @abstractmethod
    def prepare(self):
        """Validate or prepare source content before staging the new output."""

    @abstractmethod
    def render(self, output: BuildDirectory):
        """Generate pages and assets into the isolated staging directory."""

    def publishMetadata(self, output: BuildDirectory):
        """Optionally publish feeds and search metadata for rendered pages."""

    @abstractmethod
    def writeHostingFiles(self, output: BuildDirectory):
        """Apply the site's own hosting and indexing policy."""
