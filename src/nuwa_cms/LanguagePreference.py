"""Give a website the shared rule that picks a reader's language, for its pages or its Worker."""

from .ScriptLibrary import ScriptLibrary


class LanguagePreference:
    CLASS_NAME = 'LanguagePreference'
    FILENAME = f'{CLASS_NAME}.js'

    def __init__(self, config):
        self.config = config

    @property
    def settings(self):
        """Return the argument of the JavaScript class."""
        return {
            'locales': [{'key': locale.key, 'language': locale.language} for locale in self.config.locales.values()],
            'defaultLocale': self.config.defaultLocale,
        }

    @property
    def source(self):
        """Return the class for a page, or for a Worker kept in a single file."""
        return ScriptLibrary.read(self.FILENAME)

    @property
    def moduleSource(self):
        """Return the class as a module that other files import."""
        return f'{self.source}\nexport {{{self.CLASS_NAME}}};\n'
