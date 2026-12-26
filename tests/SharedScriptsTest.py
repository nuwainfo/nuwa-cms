#!/usr/bin/env python
# -*- coding: utf-8 -*-
# $Id$
#
# Copyright (c) 2026 Nuwa Information Co., Ltd, All Rights Reserved.
#
# Licensed under the Proprietary License,
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at our web site.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# $Author$
# $Date$
# $Revision$
"""Run the shared browser and Worker scripts the way that websites publish them."""

import json
import subprocess
from unittest import TestCase

from nuwa_cms import Analytics, LanguagePreference, LocaleConfig, SiteConfig


class ScriptTestBase(TestCase):
    @classmethod
    def runScript(cls, script, data):
        """Run a module in Node.js with `data` in scope and return the value that it prints as JSON."""
        source = f'const data = {json.dumps(data)};\n{script}'
        result = subprocess.run(['node', '--input-type=module'], input=source, capture_output=True, text=True,
                                timeout=30)
        if result.returncode:
            raise AssertionError(result.stderr)

        return json.loads(result.stdout)


class LanguagePreferenceTest(ScriptTestBase):
    COOKIE = 'language'
    WORKER_READERS = (
        ('zh-TW,zh;q=0.9,en;q=0.8', '', 'zh-hant'),
        ('zh-HK', '', 'zh-hant'),
        ('zh-Hant-CN', '', 'zh-hant'),
        ('zh', '', 'zh-hant'),
        ('zh-CN,zh;q=0.9', '', 'zh-hans'),
        ('zh-SG', '', 'zh-hans'),
        ('zh-MY', '', 'zh-hans'),
        ('zh-Hans-TW', '', 'zh-hans'),
        ('en-US,en;q=0.9', '', 'en'),
        ('ja,zh-TW;q=0.8,en;q=0.5', '', 'zh-hant'),
        ('zh-TW;q=0.4, en;q=0.8', '', 'en'),
        ('zh-CN;q=0, en;q=0.8', '', 'en'),
        ('fr,de;q=0.8', '', 'en'),
        ('en-US', 'theme=dark; language=zh-hant', 'zh-hant'),
        ('zh-TW', 'language=en', 'en'),
        ('zh-TW', 'language=removed', 'zh-hant'),
        ('zh-TW', 'site-language=en', 'zh-hant'),
    )

    @staticmethod
    def _createPreference(defaultLocale):
        locales = [
            LocaleConfig('zh-hant', 'zh-hant', 'zh-Hant', 'Articles'),
            LocaleConfig('en', 'en', 'en', 'Articles'),
            LocaleConfig('zh-hans', 'zh-hans', 'zh-Hans', 'Articles'),
        ]

        return LanguagePreference(SiteConfig('Test site', 'https://example.com/', locales, defaultLocale=defaultLocale))

    def _visitWorker(self, preference, readers):
        script = preference.moduleSource + '''
            const preference = new LanguagePreference(data.settings);
            console.log(JSON.stringify(data.readers.map(([language, cookie]) => preference.chooseFromHeaders(
                new Headers({'Accept-Language': language, Cookie: cookie}), data.cookieName))));
        '''
        data = {'settings': preference.settings, 'cookieName': self.COOKIE,
                'readers': [(language, cookie) for language, cookie, *_unused in readers]}

        return self.runScript(script, data)

    def testReaderEntersInTheirLanguage(self):
        """Readers receive the language they chose before, otherwise their best browser language."""
        for defaultLocale in ('zh-hant', 'en'):
            chosen = self._visitWorker(self._createPreference(defaultLocale), self.WORKER_READERS)

            for (language, cookie, expected), locale in zip(self.WORKER_READERS, chosen, strict=True):
                with self.subTest(defaultLocale=defaultLocale, language=language, cookie=cookie):
                    self.assertEqual(locale, expected, 'The reader should receive a language they can read')

    def testReaderWithoutLanguageGetsTheSiteDefault(self):
        """A visitor that states no language, such as a crawler, receives the site's own language."""
        for defaultLocale in ('zh-hant', 'en'):
            with self.subTest(defaultLocale=defaultLocale):
                chosen = self._visitWorker(self._createPreference(defaultLocale), (('', ''), ('*', '')))
                self.assertEqual(chosen, [defaultLocale] * 2, 'The site language should be the default')

    def testPageUsesTheSameRuleAsWorker(self):
        """A static page without a Worker sends the reader to the same language."""
        preference = self._createPreference('zh-hant')
        script = '''
            import vm from 'node:vm';
            const visit = ([saved, languages]) => vm.runInNewContext(
                `(() => {
                    ${data.source}
                    return new LanguagePreference(settings).choose(saved, navigator.languages);
                })()`,
                {settings: data.settings, saved, navigator: {languages}});
            console.log(JSON.stringify(data.readers.map(visit)));
        '''
        readers = [(None, ['ja', 'zh-TW']), (None, ['zh-CN', 'en']), (None, []), ('en', ['zh-TW'])]
        data = {'source': preference.source, 'settings': preference.settings, 'readers': readers}

        self.assertEqual(self.runScript(script, data), ['zh-hant', 'zh-hans', 'zh-hant', 'en'],
                         'The page and the Worker should agree')


class AnalyticsTest(ScriptTestBase):
    # The page around the loader: only the parts of the browser that the loader reads or changes.
    PAGE = '''
        import vm from 'node:vm';
        const visit = ({hostname, navigator}) => {
            const added = [];
            const document = {
                currentScript: {dataset: data.dataset},
                createElement: () => ({dataset: {}}),
                head: {append: (script) => added.push({src: script.src, dataset: script.dataset})},
            };
            vm.runInNewContext(data.source, {document, navigator, location: {hostname}, URL});
            return added;
        };
        console.log(JSON.stringify(data.visitors.map(visit)));
    '''

    @staticmethod
    def _readDataset(analytics):
        """Convert data-website-id to websiteId, as browsers do."""
        dataset = {}
        for name, value in analytics.attributes.items():
            first, *others = name.removeprefix('data-').split('-')
            dataset[first + ''.join(map(str.capitalize, others))] = value

        return dataset

    def _visit(self, analytics, *visitors):
        return self.runScript(self.PAGE, {'source': analytics.source, 'dataset': self._readDataset(analytics),
                                          'visitors': visitors})

    def testOfficialSiteCountsConsentingVisitors(self):
        """Visits count on the official site, and neither on previews nor for readers who opt out."""
        analytics = Analytics('https://traffic.example.com/', 'site-1', 'www.example.com')
        counted, preview, doNotTrack, privacyControl = self._visit(
            analytics,
            {'hostname': 'www.example.com', 'navigator': {}},
            {'hostname': 'preview.example.dev', 'navigator': {}},
            {'hostname': 'www.example.com', 'navigator': {'doNotTrack': '1'}},
            {'hostname': 'www.example.com', 'navigator': {'globalPrivacyControl': True}},
        )

        self.assertEqual([script['src'] for script in counted], ['https://traffic.example.com/script.js'],
                         'The visit counter should load')
        self.assertEqual(counted[0]['dataset']['websiteId'], 'site-1', 'The visit should belong to this site')
        self.assertNotIn('excludeSearch', counted[0]['dataset'], 'Campaign parameters should be kept by default')

        for name, scripts in (('preview', preview), ('doNotTrack', doNotTrack), ('privacyControl', privacyControl)):
            with self.subTest(visitor=name):
                self.assertEqual(scripts, [], 'This visit should not be counted')

    def testSiteAddsRecordingAndHidesQueries(self):
        """A site can record sessions and leave query strings out of its reports."""
        analytics = Analytics('https://traffic.example.com/', 'site-1', 'www.example.com',
                              recordsSessions=True, excludesQuery=True)
        [scripts] = self._visit(analytics, {'hostname': 'www.example.com', 'navigator': {}})

        self.assertEqual([script['src'].rsplit('/', 1)[1] for script in scripts], ['script.js', 'recorder.js'],
                         'The recorder should follow the counter')
        self.assertTrue(all(script['dataset']['excludeSearch'] == 'true' for script in scripts),
                        'Reports should leave query strings out')

    def testPageCarriesTheLoaderSettings(self):
        """The published tag holds every setting that the loader reads, safely quoted."""
        tag = Analytics('https://traffic.example.com/?a=1&b=2', 'site-1', 'www.example.com').tag('/js/analytics.js')

        self.assertIn('src="/js/analytics.js" defer', tag, 'The page should load the published file')
        self.assertIn('data-endpoint="https://traffic.example.com/?a=1&amp;b=2"', tag, 'Values should be escaped')
