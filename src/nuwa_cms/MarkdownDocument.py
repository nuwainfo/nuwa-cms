"""Read a Markdown document with YAML frontmatter."""

from dataclasses import dataclass
from pathlib import Path
import re

import yaml
from yaml.constructor import ConstructorError


class UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) == len(node.value):
            return mapping

        keys = set()
        for keyNode, valueNode in node.value:
            key = self.construct_object(keyNode, deep=deep)
            if key in keys:
                raise ConstructorError('while constructing a mapping', node.start_mark,
                                       f'duplicate key {key!r}', keyNode.start_mark)

            keys.add(key)

        return mapping


@dataclass(frozen=True)
class MarkdownDocument:
    path: Path
    metadata: dict
    body: str

    _FRONTMATTER = re.compile(r'\A---\n(.*?)\n---(?:\n|\Z)(.*)\Z', re.S)

    @classmethod
    def read(cls, path: Path):
        raw = path.read_text(encoding='utf-8')
        match = cls._FRONTMATTER.fullmatch(raw)
        if not match:
            raise ValueError(f'{path}: YAML frontmatter required')

        try:
            metadata = yaml.load(match.group(1), Loader=UniqueKeyLoader)
        except yaml.YAMLError as error:
            raise ValueError(f'{path}: invalid YAML: {error}') from error

        if not isinstance(metadata, dict):
            raise ValueError(f'{path}: frontmatter must be a mapping')

        return cls(path, metadata, match.group(2))

    @classmethod
    def readMetadata(cls, path: Path):
        return cls.read(path).metadata

    @classmethod
    def readParts(cls, path: Path):
        document = cls.read(path)
        return document.metadata, document.body
