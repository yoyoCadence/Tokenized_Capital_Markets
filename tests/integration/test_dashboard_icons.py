"""The local dashboard serves its home-screen icons and manifest (presentation only)."""
from contextlib import contextmanager
import http.client
from http.server import ThreadingHTTPServer
import json
import threading
import unittest

from engine.server import handler_factory
from engine.storage import ROOT


@contextmanager
def http_api(root):
    handler = handler_factory(root, True)
    handler.log_message = lambda self, *args: None
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def get(port, path):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.request("GET", path)
    response = conn.getresponse()
    return response.status, response.getheader("Content-Type"), response.read()


class DashboardIconTests(unittest.TestCase):
    def test_page_links_manifest_and_icons_are_served(self):
        with http_api(ROOT) as port:
            status, _, html = get(port, "/")
            self.assertEqual(status, 200)
            self.assertIn(b'<link rel="apple-touch-icon" href="/icons/apple-touch-icon.png">', html)
            self.assertIn(b'<link rel="manifest" href="/manifest.webmanifest">', html)
            status, mime, body = get(port, "/manifest.webmanifest")
            self.assertEqual(status, 200)
            self.assertTrue(mime.startswith("application/manifest+json"))
            manifest = json.loads(body)
            self.assertTrue(any(icon["purpose"] == "maskable" for icon in manifest["icons"]))
            for src in {"/icons/apple-touch-icon.png", *(icon["src"] for icon in manifest["icons"])}:
                status, mime, body = get(port, src)
                self.assertEqual(status, 200, src)
                self.assertTrue(mime.startswith("image/"), src)
                self.assertGreater(len(body), 500, src)

    def test_unlisted_paths_stay_unserved(self):
        with http_api(ROOT) as port:
            self.assertEqual(get(port, "/icons/")[0], 404)
            self.assertEqual(get(port, "/icons/../README.md")[0], 404)


if __name__ == "__main__":
    unittest.main()
