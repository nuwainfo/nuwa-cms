"""Manage generated output and copy static asset trees."""

from pathlib import Path
import shutil


class BuildDirectory:
    def __init__(self, directory: Path):
        self.directory = directory

    def reset(self):
        if self.directory.exists():
            shutil.rmtree(self.directory)

        self.directory.mkdir(parents=True)

    def copyAssets(self, source: Path, destination: Path):
        shutil.copytree(source, self.directory / destination, dirs_exist_ok=True)
