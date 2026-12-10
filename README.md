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
`Article.read` validates the common publication contract: non-empty title and
summary (`description`), a valid slug, publication date and status, and a
boolean `draft` (default false). Invalid articles raise an error identifying
the source file before they can reach listings or feeds.
`ArticleCatalog` reads article directories and accepts a site-specific validation
callback for additional editorial rules. The catalog validates all sources before
returning articles and rejects duplicate slugs within a locale, including review
articles and private drafts. `Article` supplies publication status,
visibility, slug, article route and publication date. `SiteConfig` and `LocaleConfig` own site identity and localized URL paths.
`SiteFeeds` accepts a localized site configuration and
a catalog factory; it delegates XML serialization to `RSSFeed`.
`BuildDirectory` owns output reset and static asset copying.

Renderers remain in their consuming sites: MkDocs Material for Company Notes,
and the licensed legacy HTML overlay for Nuwa Information. Never place
site content, proprietary theme assets or credentials in this shared repository.
The existing sites' full acceptance suites remain mandatory for upgrading
their dependency. No theme or production routing change is implied by
installing this library.

## Site build lifecycle

`SiteBuilder(directory, renderer).build()` prepares and validates sources before
rendering pages and assets in an isolated sibling directory, publishes optional
metadata, and writes hosting files. Only a complete staged site replaces the
previous output. A failed render, metadata or hosting phase leaves the last-good
site intact. The directory replacement uses same-filesystem renames with rollback;
it is not a concurrent-reader atomic swap. Run one builder per output directory. `Renderer` is the consumer interface: site-specific
content preparation, templates, routing, RSS/SEO policy and hosting configuration
stay in the consuming repository. A failed phase stops the build; a clean rebuild
removes withdrawn pages. The builder does not deploy or change DNS.

YAML frontmatter uses a safe loader that rejects duplicate mapping keys,
including conflicting YAML merge keys, before publication. Locale keys and
non-empty prefixes must be a single ASCII alphanumeric segment with optional
hyphen/underscore separators; an empty prefix is reserved for the root locale.

## Article indexes

`ArticleIndex` selects visible articles by category or tag and provides recent,
editorial-priority featured, and date-ordered pinned listings. `Pagination`
partitions ordered items and exposes page numbers and next-page state without
owning the consuming renderer's routes. Review articles remain visible; drafts
do not appear in the index. RSS still includes published articles only.

## SEO and discovery

`PageSEO` renders localized alternate links, RSS discovery and social metadata.
`Sitemap.reconcile` filters renderer-generated sitemaps using the consumer's
indexability policy and actual source modification dates. Preview sites must
retain their noindex policy and may omit sitemaps entirely.

## Consumer acceptance tests

`nuwa_cms.testing.BrowserTestBase` serves a generated static site over HTTP and
starts a real Selenium Chrome session. Consumer test classes set `siteDirectory`
and keep their page objects and assertions local. Install Selenium only for tests.

## Cross-repository compatibility

The public CMS workflow runs the core suite and the full public Company Notes
validation suite on the same candidate revision. The reusable installation
action replaces the CMS requirement in a temporary file and checks pip's
recorded VCS commit, without modifying the consumer's dependency pin.

The private consumer owns the four-suite release gate: core, Company Notes,
snapshot and editorial validation. Run its workflow manually with the reviewed
64-character candidate SHA before releasing a new dependency revision. A daily
check tests public main without deploying; consumer PRs test their proposed pin.
Review the private gate results before updating both consumer pins and merging.
No cross-repository write token or private checkout belongs in the public CMS CI.
The public workflow emits the stable `CMS public release gate` check; its
aggregate job fails if either required public suite does not succeed. The private
workflow emits `Private CMS release gate` for all four suites and revision
resolution. The repository administrator must explicitly select those checks
in the respective branch rules. The private gate is not a required status check
on the public CMS repository; public CI cannot see private acceptance results.

The shared CI interfaces are pinned by commit in consumers; update their
references when changing the workflow contract. CMS package versions change
only for library releases, not for CI-only changes.
