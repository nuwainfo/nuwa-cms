"""Exercise the installed contact resource and SMTP protocol with isolated service boundaries."""

import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

from nuwa_cms import ContactForm
from nuwa_cms.ContactFormFixture import ContactFormFixture


class ContactFormTest(TestCase):
    def testVisitorInquiriesReachOnlyTheConfiguredMailbox(self):
        scenario = Path(__file__).with_name('ContactFormScenario.mjs')

        with TemporaryDirectory() as directory:
            script = Path(directory) / scenario.name
            script.write_text(ContactForm().workerSource + '\n' + ContactFormFixture().source + '\n' +
                              scenario.read_text(encoding='utf-8'),
                              encoding='utf-8')

            result = subprocess.run(['node', '--test', str(script)], capture_output=True, text=True, timeout=30)

        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def testReaderCanCompleteChallengeAfterOpeningForm(self):
        scenario = Path(__file__).with_name('ContactFormClientScenario.mjs')

        with TemporaryDirectory() as directory:
            script = Path(directory) / scenario.name
            source = 'const clientSource = ' + json.dumps(ContactForm().clientSource) + ';\n'
            script.write_text(source + scenario.read_text(encoding='utf-8'), encoding='utf-8')

            result = subprocess.run(['node', '--test', str(script)], capture_output=True, text=True, timeout=30)

        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
