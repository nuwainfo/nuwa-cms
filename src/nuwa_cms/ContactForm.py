"""Publish the shared contact form contract for a site's Worker and browser."""

import json

from .ScriptLibrary import ScriptLibrary


class ContactForm:
    @property
    def fields(self):
        return json.loads(ScriptLibrary.read('ContactFields.json'))

    @property
    def workerSource(self):
        fields = json.dumps({name: {'required': rule['required'], 'maxLength': rule['max_length']}
                             for name, rule in self.fields.items()}, separators=(',', ':'))
        return '\n'.join((f'const contactFields = {fields};',
                          ScriptLibrary.read('ContactInquiry.js'),
                          ScriptLibrary.read('SMTPClient.js'),
                          ScriptLibrary.read('ContactFormHandler.js')))

    @property
    def clientSource(self):
        return ScriptLibrary.read('ContactFormClient.js')
