"""Install the selected CMS commit without modifying consumer source files."""

from importlib.metadata import distribution
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


class ConsumerDependencies:
    CMS_REQUIREMENT = re.compile(
        r'^nuwa-cms @ git\+https://github\.com/nuwainfo/nuwa-cms\.git@([0-9a-f]{64})$',
        re.MULTILINE)
    REVISION = re.compile(r'[0-9a-f]{64}')

    def __init__(self, root: Path, candidate: str):
        self.root = root
        self.candidate = candidate

    def _requirements(self):
        original = (self.root / 'requirements.txt').read_text(encoding='utf-8')
        matches = list(self.CMS_REQUIREMENT.finditer(original))
        if len(matches) != 1:
            raise ValueError('Expected exactly one immutable Nuwa CMS requirement')

        revision = self.candidate or matches[0].group(1)
        if not self.REVISION.fullmatch(revision):
            raise ValueError('CMS revision must be a complete SHA-256 commit hash')

        updated = self.CMS_REQUIREMENT.sub(
            f'nuwa-cms @ git+https://github.com/nuwainfo/nuwa-cms.git@{revision}', original)

        return revision, updated

    def install(self):
        revision, requirements = self._requirements()

        with TemporaryDirectory() as directory:
            path = Path(directory) / 'requirements.txt'
            path.write_text(requirements, encoding='utf-8')
            subprocess.run(
                [sys.executable, '-m', 'pip', 'install', '-r', str(path),
                 '-r', str(self.root / 'REQUIREMENTS_TEST.txt')],
                cwd=self.root, check=True)

        installed = json.loads(distribution('nuwa-cms').read_text('direct_url.json'))
        if installed['vcs_info']['commit_id'] != revision:
            raise ValueError(f'Installed CMS does not match requested revision: {revision}')

        print(f'Verified installed Nuwa CMS revision: {revision}', flush=True)


if __name__ == '__main__':
    ConsumerDependencies(Path.cwd(), os.environ.get('CMS_REVISION', '')).install()
