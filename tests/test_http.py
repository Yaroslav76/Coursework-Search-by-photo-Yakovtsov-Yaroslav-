import json
import unittest
from http.client import HTTPConnection
from threading import Thread

from main import Handler, MAX_BYTES, PhotoServer
from test_metadata import SAMPLES


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = PhotoServer(("127.0.0.1", 0), Handler)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()

    def request(self, method, path, body=None, headers=None):
        connection = HTTPConnection(self.server.authority, timeout=5)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.getheaders(), response.read()
        finally:
            connection.close()

    def test_home_page_has_no_store_header(self):
        status, headers, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertEqual(dict(headers)["Cache-Control"], "no-store")
        self.assertIn(b"PhotoMeta", body)

    def test_api_returns_json_and_removes_path(self):
        body = (SAMPLES / "demo-exif.jpg").read_bytes()
        headers = {"Origin": f"http://{self.server.authority}", "X-PhotoMeta": "1"}
        status, _, response = self.request("POST", "/api/metadata?name=private%2Fdemo.jpg",
                                           body, headers)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(response)["file"]["name"], "demo.jpg")

    def test_request_from_another_origin_is_rejected(self):
        headers = {"Origin": "https://example.org", "X-PhotoMeta": "1"}
        status, _, _ = self.request("POST", "/api/metadata", b"a", headers)
        self.assertEqual(status, 403)

    def test_oversized_request_is_rejected_before_reading(self):
        headers = {"Origin": f"http://{self.server.authority}", "X-PhotoMeta": "1",
                   "Content-Length": str(MAX_BYTES + 1)}
        status, _, _ = self.request("POST", "/api/metadata", b"", headers)
        self.assertEqual(status, 413)
