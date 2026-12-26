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

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.etree import ElementTree
from html import unescape

import yaml

from nuwa_cms import (
    ArticleCatalog, ArticleIndex, ArticleTranslations, BuildDirectory, FeedEntry, LocaleConfig, PageSEO, Pagination,
    Renderer, RobotsFile, RSSFeed, SiteBuilder, SiteConfig, SiteFeeds, Sitemap
)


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

    def testBuildPublishedSiteAndWithdrawArticle(self):
        """A reader sees generated pages and feed entries from the same source state."""
        self._writePost('first', 'published')
        self._writePost('review', 'review')
        self._writePost('private', 'published', draft=True)
        assets = self.root / 'assets'
        assets.mkdir()
        (assets / 'site.css').write_text('body { margin: 0; }', encoding='utf-8')
        config = SiteConfig('Test site', 'https://example.com/',
                            [LocaleConfig('en', '', 'en', 'Articles')])
        renderer = MarkdownSiteRenderer(self.catalog, config, assets)
        builder = SiteBuilder(self.output.directory, renderer)

        site = builder.build()

        self.assertTrue((site / 'blog/first/index.html').is_file(), 'Published page must exist')
        self.assertTrue((site / 'blog/review/index.html').is_file(), 'Review page must exist')
        self.assertFalse((site / 'blog/private/index.html').exists(), 'Draft page must not exist')
        self.assertTrue((site / 'assets/site.css').is_file(), 'Static assets must be copied')

        self.assertEqual((site / 'robots.txt').read_text(), 'User-agent: *\nDisallow: /\n',
                         'The renderer must retain the preview indexing policy')
        self.assertEqual([item.findtext('title') for item in
                          ElementTree.parse(site / 'feed.xml').findall('./channel/item')], ['first'],
                         'Only the published article belongs in the feed')

        self._writePost('first', 'published', draft=True)
        builder.build()

        self.assertFalse((site / 'blog/first').exists(), 'Rebuilding must remove withdrawn pages')
        self.assertEqual(ElementTree.parse(site / 'feed.xml').findall('./channel/item'), [],
                         'Withdrawn articles must disappear from RSS')
        self.assertTrue((site / 'blog/review/index.html').is_file(), 'Review page must remain')

        (self.posts / 'broken.md').write_text('No frontmatter', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'frontmatter', msg='Malformed Markdown must fail validation'):
            builder.build()
        self.assertTrue((site / 'blog/review/index.html').is_file(),
                        'Source validation must fail before removing the previous build')

    def testPreservePublishedSiteWhenRenderingFails(self):
        """An unavailable asset must not replace the reader's last complete site."""
        self._writePost('first', 'published', title='Original article')
        assets = self.root / 'assets'
        assets.mkdir()
        asset = assets / 'site.css'
        asset.write_text('body { margin: 0; }', encoding='utf-8')
        config = SiteConfig('Test site', 'https://example.com/',
                            [LocaleConfig('en', '', 'en', 'Articles')])
        builder = SiteBuilder(self.output.directory,
                              MarkdownSiteRenderer(self.catalog, config, assets))

        site = builder.build()

        previous = {path.relative_to(site): path.read_bytes()
                    for path in site.rglob('*') if path.is_file()}

        self._writePost('first', 'published', title='Revised article')
        asset.unlink()
        assets.rmdir()

        with self.assertRaises(FileNotFoundError, msg='Missing source assets must fail the build'):
            builder.build()

        remaining = {path.relative_to(site): path.read_bytes()
                     for path in site.rglob('*') if path.is_file()}
        self.assertEqual(remaining, previous, 'A failed render must preserve every last-good file')

        assets.mkdir()
        asset.write_text('body { margin: 1px; }', encoding='utf-8')

        builder.build()

        self.assertEqual(ElementTree.parse(site / 'feed.xml').findtext('./channel/item/title'),
                         'Revised article', 'Retry must publish the complete revision')
        self.assertEqual((site / 'assets/site.css').read_text(encoding='utf-8'),
                         'body { margin: 1px; }', 'Retry must include the revised asset')

    def testRejectAmbiguousYAMLPublication(self):
        """A repeated draft or status field must not silently publish an article."""
        for duplicate in ('draft: false', 'status: published'):
            with self.subTest(duplicate=duplicate):
                self._writePost('private', 'review', draft=True)
                source = self.posts / 'private.md'
                raw = source.read_text(encoding='utf-8')
                source.write_text(raw.replace('\n---\n', '\n' + duplicate + '\n---\n', 1),
                                  encoding='utf-8')

                with self.assertRaisesRegex(ValueError, 'duplicate.*' + duplicate.split(':')[0],
                                            msg='Ambiguous YAML must fail before publication'):
                    list(self.catalog.visibleArticles())

    def testRejectUnsafeLocaleRoutes(self):
        """A broken locale configuration must not direct generated files outside the site."""
        for key, prefix in (('en', '../outside'), ('en', '/absolute'), ('en', 'en/../other'),
                            ('en', 'en\\\\other'), ('en', '%2e%2e'), ('en', 'en?x=1'),
                            ('../outside', 'en'), ('en', '//example.com'), ('en', 'en/')):
            with self.subTest(key=key, prefix=prefix):
                with self.assertRaisesRegex(ValueError, 'Invalid locale',
                                            msg='Unsafe locale routes must fail at configuration'):
                    SiteConfig('Test site', 'https://example.com/',
                               [LocaleConfig(key, prefix, 'en', 'Articles')])

    def testRejectUnknownDefaultLanguage(self):
        """A site cannot fall back to a language that it does not have."""
        locales = [LocaleConfig('en', '', 'en', 'Articles')]

        self.assertEqual(SiteConfig('Test site', 'https://example.com/', locales).defaultLocale, 'en',
                         'The first language should be the default')
        with self.assertRaisesRegex(ValueError, 'Unknown default locale',
                                    msg='A misspelled default language must fail at configuration'):
            SiteConfig('Test site', 'https://example.com/', locales, defaultLocale='zh-hant')

    def testSiteRequiresItsOwnLocaleFields(self):
        """A site that shows link previews can make the preview language required, beside fields of its own."""
        @dataclass(frozen=True)
        class PreviewLocale(LocaleConfig):
            theme: str
            ogLocale: str

        locale = PreviewLocale(key='en', prefix='', language='en', description='Articles', theme='light',
                               ogLocale='en_US', label='English')
        self.assertEqual((locale.theme, locale.ogLocale, locale.label), ('light', 'en_US', 'English'),
                         'The site should read shared and own fields alike')

        with self.assertRaisesRegex(TypeError, 'ogLocale', msg='A forgotten required field must fail'):
            PreviewLocale(key='en', prefix='', language='en', description='Articles', theme='light')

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

    def testPublishLocalizedFeeds(self):
        """A reader subscribes to the correct localized article and feed URL."""
        locales = (
            LocaleConfig('zh-hant', '', 'zh-Hant', 'Articles'),
            LocaleConfig('en', 'en', 'en', 'English articles'),
        )
        config = SiteConfig('Test site', 'https://example.com/', locales)

        self._writePost('first', 'published', title='中文文章')
        translated = self.root / 'en'
        translated.mkdir()
        (translated / 'first.md').write_text(
            (self.posts / 'first.md').read_text(encoding='utf-8').replace('中文文章', 'English article'),
            encoding='utf-8')

        catalogs = {'zh-hant': self.catalog, 'en': ArticleCatalog(translated)}
        SiteFeeds(config, catalogs.__getitem__).write(self.output.directory)

        for locale, title in zip(locales, ('中文文章', 'English article')):
            with self.subTest(locale=locale.key):
                channel = ElementTree.parse(self.output.directory / locale.prefix / 'feed.xml').find('channel')
                baseURL = 'https://example.com/' + (locale.prefix + '/' if locale.prefix else '')

                self.assertEqual(channel.findtext('link'), baseURL, 'Feed must use the locale URL')
                self.assertEqual(channel.findtext('language'), locale.language, 'Feed must use the locale language')

                item = channel.find('item')
                self.assertEqual(item.findtext('title'), title, 'Reader must receive the localized article')
                self.assertEqual(item.findtext('link'), baseURL + 'blog/first/', 'Article must retain the localized route')

    def testReaderDiscoveryAndSearchIndex(self):
        """A reader and crawler discover only actual published language routes."""
        locales = (
            LocaleConfig('zh-hant', '', 'zh-Hant', 'Articles'),
            LocaleConfig('en', 'en', 'en', 'English articles'),
        )
        config = SiteConfig('Test site', 'https://example.com/', locales)
        seo = PageSEO(config)
        route = 'blog/first/'
        links = seo.alternateLinks(route, {'zh-hant'}, 'zh-hant')

        self.assertEqual(len(links), 2, 'Only the existing translation and default may be advertised')
        self.assertIn('https://example.com/blog/first/', links[0], 'The reader must reach the original article')
        self.assertNotIn('/en/', ''.join(links), 'A missing translation must not be advertised')
        self.assertIn('https://example.com/en/feed.xml', seo.feedDiscovery(locales[1]),
                      'RSS discovery must target the reader language')

        path = self.root / 'sitemap.xml'
        path.write_text(
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            '<url><loc>https://example.com/blog/first/</loc><lastmod>2026-12-10</lastmod></url>'
            '<url><loc>https://example.com/blog/review/</loc></url>'
            '<url><loc>https://example.com/</loc><lastmod>2026-12-10</lastmod></url></urlset>',
            encoding='utf-8')
        pages = {'https://example.com/blog/first/': '2026-12-01',
                 'https://example.com/blog/review/': None, 'https://example.com/': None}
        Sitemap.reconcile(path, pages, {'https://example.com/blog/review/'})
        namespace = {'s': Sitemap.NAMESPACE}
        entries = {entry.findtext('s:loc', namespaces=namespace): entry.findtext('s:lastmod', namespaces=namespace)
                   for entry in ElementTree.parse(path).getroot()}

        self.assertEqual(entries, {'https://example.com/blog/first/': '2026-12-01',
                                   'https://example.com/': None},
                         'Index must exclude review pages and use source dates, not build dates')

    def testCrawlerFindsPublicPagesOnly(self):
        """A crawler reads the sitemap of a public site and stays away from a preview."""
        self.output.reset()
        site = self.output.directory
        urls = ['https://example.com/', 'https://example.com/en/?a=1&b=2']

        Sitemap.write(site, urls)
        RobotsFile.writePublic(site, ['https://example.com/sitemap.xml'])

        locations = ElementTree.parse(site / 'sitemap.xml').findall('./s:url/s:loc', {'s': Sitemap.NAMESPACE})
        self.assertEqual([location.text for location in locations], urls, 'Every public page should be listed once')
        self.assertEqual((site / 'robots.txt').read_text(encoding='utf-8'),
                         'User-agent: *\nAllow: /\nSitemap: https://example.com/sitemap.xml\n',
                         'The crawler should find the sitemap')

        with self.assertRaisesRegex(ValueError, 'Duplicate sitemap entry',
                                    msg='Two pages must not claim the same address'):
            Sitemap.write(site, urls + urls[:1])

        RobotsFile.writePrivate(site)
        self.assertEqual((site / 'robots.txt').read_text(encoding='utf-8'), 'User-agent: *\nDisallow: /\n',
                         'The preview should stay out of search results')

    def testTranslationsStayInStep(self):
        """An editor learns about every translation that is missing or appears at another place or time."""
        translations = ArticleCatalog(self.root / 'en')
        self._writePost('first', 'published', title='中文文章')
        self._writePost('second', 'published', overrides={'line': 'blue'})
        self._writePost('first', 'published', title='English article', directory=translations.directory)
        self._writePost('second', 'published', overrides={'line': 'blue'}, directory=translations.directory)
        check = ArticleTranslations({'zh-hant': self.catalog, 'en': translations}, 'zh-hant', siteFields=('line',))

        self.assertEqual(check.validate(), 2, 'Translated titles should be free to differ')

        self._writePost('first', 'review', overrides={'date': date(2026, 12, 11)}, directory=translations.directory)
        self._writePost('second', 'published', overrides={'line': 'red'}, directory=translations.directory)
        self._writePost('third', 'published')
        self._writePost('extra', 'published', directory=translations.directory)

        with self.assertRaises(ValueError, msg='Differences must stop the build') as failure:
            check.validate()

        for difference in ('en/first.md: date differs', 'en/first.md: status differs', 'en/second.md: line differs',
                           'third.md: missing en translation', 'en/extra.md: no source article'):
            with self.subTest(difference=difference):
                self.assertIn(difference, str(failure.exception), 'One report should name every difference')

    def testBrowseArticleTopicsAndPages(self):
        """Readers find recent, featured and topic articles without private drafts."""
        posts = (
            ('older-feature', 'published', {'date': '2026-12-01', 'featured': True,
                                           'featured_order': 1, 'categories': ['AI'], 'tags': ['MCP']}),
            ('new-feature', 'review', {'date': '2026-12-09', 'featured': True,
                                       'featured_order': 2, 'categories': 'AI', 'tags': 'MCP'}),
            ('latest', 'published', {'date': '2026-12-10', 'categories': ['Systems'], 'tags': ['MCP']}),
            ('private', 'published', {'date': '2026-12-10', 'draft': True,
                                      'featured': True, 'categories': ['AI'], 'tags': ['MCP']}),
        )
        for slug, status, fields in posts:
            self._writePost(slug, status, overrides=fields)

        index = ArticleIndex(self.catalog.readArticles())
        self.assertEqual([article.slug for article in index.recent],
                         ['latest', 'new-feature', 'older-feature'], 'Recent articles exclude drafts')
        self.assertEqual([article.slug for article in index.featured],
                         ['older-feature', 'new-feature'], 'Editorial priority controls featured articles')
        self.assertEqual([article.slug for article in index.featuredFirst],
                         ['new-feature', 'older-feature', 'latest'], 'Pinned listing is ordered by date')

        self.assertEqual([article.slug for article in index.inCategory('AI')],
                         ['new-feature', 'older-feature'], 'Topic lists include visible review articles')
        self.assertEqual([article.slug for article in index.withTag('MCP')],
                         ['latest', 'new-feature', 'older-feature'], 'Tag lists preserve recent order')

        pages = list(Pagination(index.recent, 2).pages)
        self.assertEqual([[article.slug for article in page.items] for page in pages],
                         [['latest', 'new-feature'], ['older-feature']], 'Every visible article appears once')
        self.assertEqual([(page.number, page.hasNext) for page in pages],
                         [(1, True), (2, False)], 'The final page has no next link')
        self.assertEqual(list(Pagination([], 2).pages), [], 'An empty listing has no pages')

    def testRejectConflictingArticleRoutes(self):
        """A second source cannot claim an existing article route even while under review."""
        self._writePost('original', 'published')
        self._writePost('replacement', 'review', overrides={'slug': 'original'})

        with self.assertRaisesRegex(ValueError, 'duplicate slug.*original',
                                    msg='An ambiguous article identity must stop a build'):
            list(self.catalog.visibleArticles())

        self._writePost('replacement', 'review', draft=True, overrides={'slug': 'original'})
        with self.assertRaisesRegex(ValueError, 'duplicate slug.*original',
                                    msg='A private draft must not reserve another article identity'):
            list(self.catalog.visibleArticles())

    def testRejectMalformedArticle(self):
        """An invalid Markdown source fails the build rather than disappearing."""
        (self.posts / 'broken.md').write_text('No frontmatter', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'frontmatter',
                                    msg='Malformed Markdown must not enter a published feed'):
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
            {'featured': 'false'},
            {'featured_order': True},
            {'categories': [None]},
            {'tags': [' ']},
        )

        for fields in invalidFields:
            with self.subTest(fields=fields):
                self._writePost('invalid', 'published', overrides=fields)
                with self.assertRaisesRegex(ValueError, 'invalid.md',
                                            msg='Invalid article metadata must identify the source file'):
                    list(self.catalog.visibleArticles())

    def _writePost(self, slug, status, *, draft=False, title=None, overrides=None, directory=None):
        metadata = {
            'title': title or slug, 'slug': slug, 'date': date(2026, 12, 10),
            'description': 'A <summary> & 文章', 'status': status, 'draft': draft
        }
        metadata.update(overrides or {})

        directory = directory or self.posts
        directory.mkdir(exist_ok=True)
        source = directory / f'{slug}.md'
        source.write_text('---\n' + yaml.safe_dump(metadata, allow_unicode=True) +
                          '---\n# Article\n\nFull body.\n', encoding='utf-8')

    def _buildFeed(self):
        self.output.reset()
        entries = (FeedEntry(article.metadata['title'], 'https://example.com/' + article.route,
                             article.metadata['description'], article.publishedDate)
                   for article in self.catalog.readArticles() if article.isPublished)
        path = self.feed.write(self.output.directory, entries)

        return ElementTree.parse(path).findall('./channel/item')


class MarkdownSiteRenderer(Renderer):
    """A minimal consumer rendering the actual Markdown article catalog."""

    def __init__(self, catalog, config, assets):
        self.catalog = catalog
        self.config = config
        self.assets = assets

    def prepare(self):
        self.articles = list(self.catalog.visibleArticles())

    def render(self, output):
        for article in self.articles:
            destination = output.directory / article.route / 'index.html'
            destination.parent.mkdir(parents=True)
            destination.write_text(article.body, encoding='utf-8')

        output.copyAssets(self.assets, Path('assets'))

    def publishMetadata(self, output):
        SiteFeeds(self.config, lambda key: self.catalog).write(output.directory)

    def writeHostingFiles(self, output):
        (output.directory / 'robots.txt').write_text(
            'User-agent: *\nDisallow: /\n', encoding='utf-8')
