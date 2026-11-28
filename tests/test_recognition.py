import importlib.util
import json
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from core.recognition import RecognitionUnavailable, recognize_photo
from main import Handler, PhotoServer

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class RecognitionTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("onnxruntime"), "Install the optional dependencies")
    def test_bundled_model_returns_three_ranked_labels(self):
        data = (EXAMPLES / "demo-cat.png").read_bytes()
        predictions = recognize_photo(data)["predictions"]
        scores = [prediction["score"] for prediction in predictions]
        self.assertEqual(len(predictions), 3)
        self.assertEqual(predictions[0]["label"], "Egyptian cat")
        self.assertTrue(all(0 <= score <= 1 for score in scores))
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_recognition_unavailable_returns_readable_error(self):
        with PhotoServer(("127.0.0.1", 0), Handler) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            connection = HTTPConnection(server.authority, timeout=5)
            try:
                with patch("main.recognize_photo", side_effect=RecognitionUnavailable("Нет модели.")):
                    connection.request(
                        "POST", "/api/recognize", b"image",
                        {"Origin": f"http://{server.authority}", "X-PhotoMeta": "1"},
                    )
                    response = connection.getresponse()
                    self.assertEqual(response.status, 503)
                    self.assertEqual(json.load(response), {"error": "Нет модели."})
            finally:
                connection.close()
                server.shutdown()
                thread.join()
