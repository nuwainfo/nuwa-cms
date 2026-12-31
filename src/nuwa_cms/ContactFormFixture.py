"""An isolated Turnstile and SMTP boundary for contact form acceptance tests."""

from .ScriptLibrary import ScriptLibrary


class ContactFormFixture:
    @property
    def source(self):
        return ScriptLibrary.read('ContactFormFixture.js')
