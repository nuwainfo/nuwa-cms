"""Tell search engines whether they may read a website."""


class RobotsFile:
    FILENAME = 'robots.txt'

    @classmethod
    def _write(cls, site, rule, sitemapURLs=()):
        lines = ['User-agent: *', rule, *(f'Sitemap: {url}' for url in sitemapURLs)]
        (site / cls.FILENAME).write_text('\n'.join(lines) + '\n', encoding='utf-8')

    @classmethod
    def writePublic(cls, site, sitemapURLs):
        cls._write(site, 'Allow: /', sitemapURLs)

    @classmethod
    def writePrivate(cls, site):
        cls._write(site, 'Disallow: /')
