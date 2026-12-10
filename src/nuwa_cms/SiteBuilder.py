"""Run the shared static-site build lifecycle."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .BuildDirectory import BuildDirectory
from .Renderer import Renderer


class SiteBuilder:
    def __init__(self, directory: Path, renderer: Renderer):
        self.output = BuildDirectory(directory)
        self.renderer = renderer

    def build(self):
        self.renderer.prepare()

        parent = self.output.directory.parent
        parent.mkdir(parents=True, exist_ok=True)

        with TemporaryDirectory(prefix=f'.{self.output.directory.name}-build-', dir=parent) as workspace:
            staged = BuildDirectory(Path(workspace) / self.output.directory.name)
            staged.reset()

            self.renderer.render(staged)
            self.renderer.publishMetadata(staged)
            self.renderer.writeHostingFiles(staged)

            self.output.replaceWith(staged)

        return self.output.directory
