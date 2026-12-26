"""Read the JavaScript that websites share."""

from importlib.resources import files


class ScriptLibrary:
    DIRECTORY = files(__package__) / 'scripts'

    @classmethod
    def read(cls, name):
        return (cls.DIRECTORY / name).read_text(encoding='utf-8')
