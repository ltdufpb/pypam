#!/usr/bin/env python3
"""Serves site/ on this computer, with the same headers as nginx/pypam2.conf.  Usage: serve.py [port]"""

import http.server
import sys
from functools import partial
from pathlib import Path

SITE = Path(__file__).resolve().parent / "site"
# Programs have no internet: the page and Python can only connect to this address.
PAGE = ("default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; "
        "form-action 'none'; frame-ancestors 'none'")
# Pyodide needs to compile WebAssembly, and SDL brings pieces of JavaScript with it.
WORKER = "default-src 'self'; script-src 'self' 'wasm-unsafe-eval' 'unsafe-eval'; img-src 'self' blob: data:"
HEADERS = {
    "Cross-Origin-Opener-Policy": "same-origin",        # these three allow shared memory
    "Cross-Origin-Embedder-Policy": "require-corp",
    "Cross-Origin-Resource-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-cache",                        # the service worker keeps the files
}


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".mjs": "text/javascript",
                      ".wasm": "application/wasm", ".webmanifest": "application/manifest+json", ".json": "application/json"}

    def end_headers(self):
        for name, value in HEADERS.items():
            self.send_header(name, value)
        self.send_header("Content-Security-Policy", WORKER if self.path.split("?")[0].endswith("/worker.js") else PAGE)
        super().end_headers()

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"PyPAM 2 at http://localhost:{port}")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=SITE)).serve_forever()
