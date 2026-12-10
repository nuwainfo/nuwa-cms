"""Reconcile a renderer's sitemap with actual indexable pages."""

import xml.etree.ElementTree as ET


class Sitemap:
    NAMESPACE = 'http://www.sitemaps.org/schemas/sitemap/0.9'

    @classmethod
    def reconcile(cls, path, pages, excludedURLs):
        ET.register_namespace('', cls.NAMESPACE)
        tree = ET.parse(path)
        root = tree.getroot()

        for entry in list(root):
            location = entry.find(cls._tag('loc'))
            if location is None or not location.text:
                continue

            url = location.text
            if url not in pages:
                raise ValueError(f'Unresolvable sitemap entry: {url}')
            if url in excludedURLs:
                root.remove(entry)
                continue

            modified = pages[url]
            lastmod = entry.find(cls._tag('lastmod'))
            if modified:
                if lastmod is None:
                    lastmod = ET.SubElement(entry, cls._tag('lastmod'))
                lastmod.text = modified
            elif lastmod is not None:
                entry.remove(lastmod)

        tree.write(path, encoding='utf-8', xml_declaration=True)

    @classmethod
    def _tag(cls, name):
        return f'{{{cls.NAMESPACE}}}{name}'
