"""Run the shared static-site build lifecycle."""

from pathlib import Path

from .BuildDirectory import BuildDirectory
from .Renderer import Renderer


class SiteBuilder:
    def __init__(self, directory: Path, renderer: Renderer):
        self.output = BuildDirectory(directory)
        self.renderer = renderer

    def build(self):
        self.renderer.prepare()

        self.output.reset()

        self.renderer.render(self.output)
        self.renderer.publishMetadata(self.output)

        self.renderer.writeHostingFiles(self.output)

        return self.output.directory
