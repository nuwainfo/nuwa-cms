"""Manage generated output and copy static asset trees."""

from pathlib import Path
from tempfile import mkdtemp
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

    def replaceWith(self, staged):
        """Replace the output with a complete staged directory on the same filesystem."""
        if self.directory.is_symlink() or (self.directory.exists() and not self.directory.is_dir()):
            raise ValueError(f'Output must be a real directory: {self.directory}')

        if not self.directory.exists():
            staged.directory.rename(self.directory)
            return

        backupRoot = Path(mkdtemp(prefix=f'.{self.directory.name}-backup-', dir=self.directory.parent))
        backup = backupRoot / self.directory.name

        try:
            self.directory.rename(backup)
        except BaseException:
            backupRoot.rmdir()
            raise

        try:
            staged.directory.rename(self.directory)
        except BaseException:
            backup.rename(self.directory)
            backupRoot.rmdir()
            raise

        shutil.rmtree(backupRoot)
