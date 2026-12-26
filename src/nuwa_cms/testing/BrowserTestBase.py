"""Read the compiled site in a real Chrome browser."""

import os
from unittest import TestCase

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait

from .StaticSiteServer import StaticSiteServer


class BrowserTestBase(TestCase):
    pageLoadStrategy = 'normal'
    browserLanguages = 'zh-TW,zh'
    waitSeconds = 10

    @classmethod
    def createServer(cls):
        """Return an object with start(), stop() and url. A site with a Worker returns a server that runs it."""
        return StaticSiteServer(cls.siteDirectory)

    @classmethod
    def _createBrowser(cls):
        options = Options()
        options.page_load_strategy = cls.pageLoadStrategy

        if os.environ.get('TEST_HEADLESS', 'True').lower() != 'false':
            options.add_argument('--headless=new')

        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--window-size=1280,900')
        options.add_experimental_option('prefs', {'intl.accept_languages': cls.browserLanguages})

        return webdriver.Chrome(options=options)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not cls.siteDirectory.is_dir():
            raise RuntimeError('Build the site before running browser tests')

        server = cls.createServer()
        server.start()
        cls.addClassCleanup(server.stop)
        cls.baseURL = server.url

        cls.browser = cls._createBrowser()
        cls.addClassCleanup(cls.browser.quit)
        cls.wait = WebDriverWait(cls.browser, cls.waitSeconds)
