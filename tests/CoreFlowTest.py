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

"""Publish and edit articles using the installed CMS library."""

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.etree import ElementTree
from html import unescape

import yaml

from nuwa_cms import ArticleCatalog, BuildDirectory, FeedEntry, RSSFeed


class CoreFlowTest(TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.posts = self.root / 'posts'
        self.posts.mkdir()
        self.output = BuildDirectory(self.root / 'site')
        self.catalog = ArticleCatalog(self.posts)
        self.feed = RSSFeed('Test site', 'https://example.com/', 'Articles', 'zh-Hant')

    def testPublishReviseAndRebuild(self):
        """A public article appears in the feed, with a stable URL after revision."""
        self._writePost('first', 'published')
        self._writePost('next', 'review')
        self._writePost('private', 'published', draft=True)

        first = self._buildFeed()
        self.assertEqual(len(first), 1, 'Only published public articles appear in the feed')
        originalGUID = first[0].findtext('guid')

        self._writePost('next', 'published')
        self._writePost('first', 'published', title='Revised & improved')

        items = self._buildFeed()
        byGUID = {item.findtext('guid'): item for item in items}
        self.assertEqual(len(items), 2, 'A newly reviewed article appears once')
        self.assertEqual(byGUID[originalGUID].findtext('title'), 'Revised & improved',
                         'Editing an article preserves its identity')
        self.assertEqual(unescape(byGUID[originalGUID].findtext('description')),
                         'A <summary> & 文章', 'XML preserves the article summary')
        self.assertEqual(byGUID[originalGUID].findtext('pubDate'),
                         first[0].findtext('pubDate'), 'Editing preserves the publication date')

    def testRejectMalformedArticle(self):
        """An invalid Markdown source fails the build rather than disappearing."""
        (self.posts / 'broken.md').write_text('No frontmatter', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'frontmatter'):
            self._buildFeed()

    def testRejectInvalidPublicationMetadata(self):
        """Regression: a malformed article must not reach the visible catalog."""
        invalidFields = (
            {'title': None},
            {'description': ' '},
            {'slug': '../outside'},
            {'date': '2026-02-30'},
            {'status': 'approved'},
            {'draft': 'true'},
        )

        for fields in invalidFields:
            with self.subTest(fields=fields):
                self._writePost('invalid', 'published', overrides=fields)
                with self.assertRaisesRegex(ValueError, 'invalid.md'):
                    list(self.catalog.visibleArticles())

    def _writePost(self, slug, status, *, draft=False, title=None, overrides=None):
        metadata = {
            'title': title or slug, 'slug': slug, 'date': date(2026, 12, 10),
            'description': 'A <summary> & 文章', 'status': status, 'draft': draft
        }
        metadata.update(overrides or {})

        source = self.posts / f'{slug}.md'
        source.write_text('---\n' + yaml.safe_dump(metadata, allow_unicode=True) +
                          '---\n# Article\n\nFull body.\n', encoding='utf-8')

    def _buildFeed(self):
        self.output.reset()
        entries = (FeedEntry(article.metadata['title'], 'https://example.com/' + article.route,
                             article.metadata['description'], article.publishedDate)
                   for article in self.catalog.readArticles() if article.isPublished)
        path = self.feed.write(self.output.directory, entries)

        return ElementTree.parse(path).findall('./channel/item')
