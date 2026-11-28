from http.client import HTTPConnection
import json
from pathlib import Path
from threading import Thread
import unittest

from main import Handler, MAX_BYTES, PhotoServer


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = PhotoServer(("127.0.0.1", 0), Handler)
        cls.loop = Thread(target=cls.server.serve_forever, daemon=True)
        cls.loop.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.loop.join()

    def request(self, method, path, body=None, headers=None):
        with_connection = HTTPConnection(self.server.authority, timeout=4)
        try:
            with_connection.request(method, path, body, headers or {})
            response = with_connection.getresponse()
            return response.status, response.getheader("Cache-Control"), response.read()
        finally:
            with_connection.close()

    def photo_headers(self):
        return {"Origin": f"http://{self.server.authority}", "X-PhotoMeta": "1"}

    def test_homepage_and_api(self):
        status, cache, html = self.request("GET", "/")
        self.assertEqual((status, cache), (200, "no-store"))
        self.assertIn("PhotoMeta".encode(), html)
        image = Path(__file__).resolve().parents[1] / "examples" / "demo_exif.jpg"
        original = image.read_bytes()
        status, cache, body = self.request("POST", "/api/metadata?name=demo.jpg", original, self.photo_headers())
        self.assertEqual((status, cache), (200, "no-store"))
        self.assertEqual(json.loads(body)["file"]["name"], "demo.jpg")
        self.assertEqual(image.read_bytes(), original)

    def test_invalid_photo_is_a_readable_error(self):
        status, _, body = self.request("POST", "/api/metadata", b"broken", self.photo_headers())
        self.assertEqual(status, 422)
        self.assertIn("не распознан", json.loads(body)["error"])

    def test_request_length_limit(self):
        headers = {**self.photo_headers(), "Content-Length": str(MAX_BYTES + 1)}
        status, _, _ = self.request("POST", "/api/metadata", b"", headers)
        self.assertEqual(status, 413)

    def test_external_origin_is_rejected(self):
        headers = {"Origin": "http://example.invalid", "X-PhotoMeta": "1"}
        status, _, _ = self.request("POST", "/api/metadata", b"photo", headers)
        self.assertEqual(status, 403)

    def test_unexpected_host_is_rejected(self):
        status, _, _ = self.request("GET", "/", headers={"Host": "example.invalid"})
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
