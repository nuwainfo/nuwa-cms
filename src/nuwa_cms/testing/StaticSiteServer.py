"""Serve a generated site directory over HTTP."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread


class StaticSiteServer:
    def __init__(self, directory):
        handler = partial(SimpleHTTPRequestHandler, directory=str(directory))
        self._server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
        self._thread = Thread(target=self._server.serve_forever, daemon=True)

    @property
    def url(self):
        return f'http://127.0.0.1:{self._server.server_port}'

    def start(self):
        self._thread.start()

    def stop(self):
        self._server.shutdown()
        self._thread.join(5)
        self._server.server_close()
