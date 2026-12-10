# Nuwa CMS

A shared Python library for publishing static websites. Each website owns its
content, brand, templates, routes, deployment and editorial policy; Nuwa CMS
owns the reusable Markdown reader, article catalog, publication state, RSS
serialization, localized feed orchestration and output directory operations.

Install a reviewed revision using `pip`:

```text
nuwa-cms @ git+https://github.com/nuwainfo/nuwa-cms.git@<commit>
```

Develop locally with `python -m pip install -e .`. Run the suite using
`python -m unittest discover -s tests -p '*Test.py' -v`.

## Integration

`MarkdownDocument.read` parses YAML metadata and preserves the Markdown body.
`ArticleCatalog` reads article directories and accepts a site-specific validation
callback. `Article` supplies publication status, visibility, slug, article route
and publication date. `SiteFeeds` accepts a localized site configuration and
a catalog factory; it delegates XML serialization to `RSSFeed`.
`BuildDirectory` owns output reset and static asset copying.

Renderers remain in their consuming sites: MkDocs Material for Company Notes,
and the licensed legacy HTML overlay for Nuwa Information. Never place
site content, proprietary theme assets or credentials in this shared repository.
The existing sites' full acceptance suites remain mandatory for upgrading
their dependency. No theme or production routing change is implied by
installing this library.

## Consumer acceptance tests

`nuwa_cms.testing.BrowserTestBase` serves a generated static site over HTTP and
starts a real Selenium Chrome session. Consumer test classes set `siteDirectory`
and keep their page objects and assertions local. Install Selenium only for tests.
