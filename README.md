# Nuwa CMS

A shared Python library for publishing static websites. Each website owns its
content, brand, templates, routes, deployment and editorial policy; Nuwa CMS
owns the reusable Markdown reader, article catalog, publication state, RSS
serialization, localized feed orchestration and output directory operations.
It also owns the services that every website needs in the same form: choosing a
reader's language, counting visits, search engine files and translation checks.

Install a reviewed revision using `pip`:

```text
nuwa-cms @ git+https://github.com/nuwainfo/nuwa-cms.git@<commit>
```

Develop locally with `python -m pip install -e .`. Run the suite using
`python -m unittest discover -s tests -p '*Test.py' -v`. The script tests need Node.js.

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

## Reader language

A reader who opens an address without a language receives the page in a language
they can read. `LanguagePreference` holds this rule for every website.

```mermaid
flowchart LR
    A["Reader arrives"] --> B{"Chose a language<br/>before?"}
    B -- "Yes" --> C["That language"]
    B -- "No" --> D{"Browser language<br/>on the site?"}
    D -- "Yes" --> E["The first match"]
    D -- "No" --> F["English"]
    D -- "None stated" --> G["Site default"]
```

Chinese from China, Singapore and Malaysia is Simplified; other Chinese is
Traditional. A site without English uses its default language instead.

The rule is one JavaScript class. `source` embeds it in a page or a single-file
Worker, `moduleSource` publishes it as a module, and `settings` is its constructor
argument. `choose(saved, languages)` serves pages, and
`chooseFromHeaders(headers, cookieName)` serves Workers. The website decides where
the reader's choice is stored and which addresses follow it.

`SiteConfig` takes the default language from `defaultLocale`, or from the first
locale. `LocaleConfig` accepts the menu `label` and the link preview language
`ogLocale`.

## Visit counter

`Analytics` describes a website's [Umami](https://umami.is/) counter. The site
publishes `source` as a script file and adds `tag(src)` to its pages. The loader
counts visits on the official domain only and respects Do Not Track and Global
Privacy Control. `recordsSessions` adds session recording, and `excludesQuery`
leaves query strings, including campaign parameters, out of the reports.

## Translations

`ArticleTranslations` compares every language with the source language by file
name. It reports missing articles and any difference in the fields that decide
where and when an article appears. A website adds fields of its own with
`siteFields`.

## SEO and discovery

`PageSEO` renders localized alternate links, RSS discovery and social metadata.
`Sitemap.write` lists a site's public addresses and rejects duplicates.
`RobotsFile` opens a public site to search engines or closes a preview.
`Sitemap.reconcile` filters renderer-generated sitemaps using the consumer's
indexability policy and actual source modification dates. Preview sites must
retain their noindex policy and may omit sitemaps entirely.

## Consumer acceptance tests

`nuwa_cms.testing.BrowserTestBase` serves a generated static site over HTTP and
starts a real Selenium Chrome session. Consumer test classes set `siteDirectory`
and keep their page objects and assertions local. A website that runs a Worker
overrides `createServer` to return its own server with `start()`, `stop()` and `url`.
Install Selenium only for tests.

## Cross-repository compatibility

The public CMS workflow runs the core suite and the full validation suites of
the public websites, Company Notes and MailTrigger, on the same candidate
revision. The reusable installation
action replaces the CMS requirement in a temporary file and checks pip's
recorded VCS commit, without modifying the consumer's dependency pin.

The private consumer owns the four-suite release gate: core, Company Notes,
snapshot and editorial validation. Run its workflow manually with the reviewed
64-character candidate SHA before releasing a new dependency revision. A daily
check tests public main without deploying; consumer PRs test their proposed pin.
Review the private gate results before updating the consumer pins and merging.
No cross-repository write token or private checkout belongs in the public CMS CI.
The public workflow emits the stable `CMS public release gate` check; its
aggregate job succeeds when every public suite succeeds. The private
workflow emits `Private CMS release gate` for all four suites and revision
resolution. The repository administrator must explicitly select those checks
in the respective branch rules. The private gate is not a required status check
on the public CMS repository; public CI cannot see private acceptance results.

The shared CI interfaces are pinned by commit in consumers; update their
references when changing the workflow contract. CMS package versions change
only for library releases, not for CI-only changes.

## Website contact form

The contact form is an optional CMS module. Site generation and publishing
remain independent of it; a static-only host such as GitHub Pages supports the
CMS's static build features without a contact backend. Sites that enable the
form need a same-origin server endpoint. The supplied backend runs on Cloudflare
Workers or Pages Functions with access to `cloudflare:sockets`; the website
chooses its hosting and API routing. A static-hosted site can add a separately
deployed Worker on an appropriate same-origin route. GitHub Pages alone cannot
run the backend.

A site owns the form's labels, visual layout, placement and destination. Nuwa
CMS supplies the shared browser controller, validation, Turnstile challenge
verification, and SMTP delivery over TLS. Sites that omit the module continue
to use their own contact links and deploy their static output as usual.

```mermaid
flowchart LR
    A["Site's contact form"] --> B["Site's Pages/Worker contact resource"]
    B --> C["Nuwa CMS validation"]
    C --> D["Turnstile server verification"]
    D --> E["SMTP over TLS"]
    E --> F["Site's configured mailbox"]
```

A website embeds `ContactForm().workerSource` in its Worker and publishes
`ContactForm().clientSource` as a versioned browser script. The site's
`GET /api/contact` returns the public challenge key and action when configured;
`POST /api/contact` accepts a JSON inquiry. Route both methods to
`new ContactFormHandler(env, connect).respond(request)`, where `connect` comes
from `cloudflare:sockets`. The receiving address comes exclusively from the
deployment environment. A site can pass `{mailProfile: {siteName, timeZone, environment, labels}}`
as the handler's third argument to customize mail identity, IANA time zone and copy.
By default the message identifies the verified request host, uses UTC and English
labels. Site-specific translations and preview labels remain in the website.

### Site configuration

Set the following bindings independently for each Cloudflare Pages/Worker
environment. The public site key may be a regular runtime variable; SMTP
credentials and the Turnstile secret belong in encrypted secrets. The permitted
hostnames must match the site domains registered for the widget, with an
independent preview configuration.

| Binding | Purpose |
| --- | --- |
| `CONTACT_TURNSTILE_SITE_KEY` | Public Turnstile widget site key |
| `CONTACT_TURNSTILE_SECRET` | Secret Turnstile verification key |
| `CONTACT_HOSTNAMES` | Comma-separated exact allowed frontend hostnames |
| `CONTACT_SMTP_HOST` | SMTP submission hostname (direct, publicly trusted TLS) |
| `CONTACT_SMTP_PORT` | 587 (STARTTLS, default) or 465 (implicit TLS) |
| `CONTACT_SMTP_USERNAME` | SMTP account |
| `CONTACT_SMTP_PASSWORD` | SMTP account secret |
| `CONTACT_SMTP_FROM` | Authorized sender address |
| `CONTACT_SMTP_TO` | Site's contact mailbox |
| `CONTACT_DIAGNOSTICS` | Set to `1` only in a controlled preview to display safe failure-stage codes |

Use the SMTP provider's authorized From address; the visitor's email becomes
Reply-To. The client supports LOGIN and PLAIN authentication after successful
TLS. Cloudflare disallows normal outbound port 25 and verifies the remote TLS
certificate. An SMTP server behind Cloudflare's proxied IPs is not a suitable
socket destination. See [Workers TCP sockets](https://developers.cloudflare.com/workers/runtime-apis/tcp-sockets/).
MailTrigger supports SMTP submission at `smtp.mailtrigger.app:587`; use
the site's dedicated mailbox credentials and confirm the routing configuration
([MailTrigger documentation](https://www.mailtrigger.net/static/doc/QuickStart.html)).

The form posts name, email, message, optional company and phone, a fresh
Turnstile token, and an optional source path. The shared `ContactForm().fields` defines length, names and
required fields for the site template. Render a `data-nuwa-contact-form` form
inside a `details` element, populate the localized `data-loading`,
`data-unavailable`, `data-challenge-error`, `data-sending`,
`data-success`, `data-failure` and `data-challenge-language` attributes,
and include a `data-contact-challenge` container, submit button (initially
disabled) and live status region. The challenge loads when the visitor
opens the form. The client sends JSON from the same origin and enables
submission only after a fresh challenge; the server independently checks
origin, input size and fields, the widget action and the exact hostname.
A success response means that the SMTP server accepted the message, not that
a downstream recipient has read it. The form keeps the entered information
when delivery fails. It stores no inquiries or credentials in site artifacts;
the receiving mailbox is where inquiries are processed. Each message has a site-specific
MIME-encoded subject, verified host, source page (same-origin, path only), and the server's
submission timestamp in the configured IANA time zone. Attribution is context,
not a security decision; query strings and fragments are omitted. The email header
Date remains the time the message was prepared for sending.

### Contact form verification

Run the core suite from the installed package. The shared scenario tests
exercise STARTTLS and implicit TLS, authentication, UTF-8 messages,
configured recipients, input rejection, challenge replay and failure cases,
using isolated external-service boundaries. Consumer browser tests can reuse
`ContactFormFixture` to run the generated Worker without real email delivery.
Before enabling a site's form publicly, exercise a fresh real Turnstile
challenge and confirm a uniquely identifiable test inquiry in its authorized
destination inbox. Diagnostic stage codes identify connection, TLS, authentication, sender, recipient or message acceptance without exposing credentials, message contents or provider response text. An unconfigured environment returns HTTP 503 and the
site's other contact channels remain available.
