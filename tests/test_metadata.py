import base64
import hashlib
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from core.metadata import InvalidPhoto, coordinates, extract_metadata

SAMPLES = Path(__file__).resolve().parents[1] / "examples"


class MetadataTests(unittest.TestCase):
    def test_nested_exif_and_file_properties(self):
        path = SAMPLES / "demo-exif.jpg"
        result = extract_metadata(path.read_bytes(), path.name)
        self.assertEqual(result["file"]["format"], "JPEG")
        self.assertEqual((result["file"]["width"], result["file"]["height"]), (1200, 760))
        self.assertEqual(result["file"]["size_bytes"], path.stat().st_size)
        self.assertTrue(result["exif_present"])
        tags = {tag["key"]: tag["value"] for tag in result["exif"]}
        self.assertEqual(tags["Model"], "Sample Camera")
        self.assertEqual(tags["DateTimeOriginal"], "2026:10:18 16:35:20")
        self.assertEqual(tags["ExposureTime"], "1/125")
        self.assertEqual(tags["ISOSpeedRatings"], "200")
        self.assertEqual(result["gps"], {"latitude": 0.0, "longitude": -25.5})

    def test_png_without_exif(self):
        path = SAMPLES / "demo-no-exif.png"
        result = extract_metadata(path.read_bytes(), path.name)
        self.assertEqual(result["file"]["format"], "PNG")
        self.assertFalse(result["exif_present"])
        self.assertEqual(result["exif"], [])
        self.assertEqual(result["gps"], {})

    def test_webp_with_exif(self):
        data = BytesIO()
        exif = Image.Exif()
        exif[272] = "WebP Example"
        Image.new("RGB", (12, 8)).save(data, "WEBP", exif=exif)
        result = extract_metadata(data.getvalue(), "example.webp")
        self.assertEqual(result["file"]["format"], "WEBP")
        self.assertEqual(result["exif"][0]["value"], "WebP Example")

    def test_file_format_is_determined_by_contents(self):
        data = (SAMPLES / "demo-no-exif.png").read_bytes()
        self.assertEqual(extract_metadata(data, "fake.jpg")["file"]["format"], "PNG")

    def test_empty_and_corrupted_files(self):
        demo = (SAMPLES / "demo-exif.jpg").read_bytes()
        for data in (b"", b"not an image", demo[:2000]):
            with self.subTest(length=len(data)), self.assertRaises(InvalidPhoto):
                extract_metadata(data, "error.jpg")

    def test_unsupported_format(self):
        data = BytesIO()
        Image.new("RGB", (4, 4)).save(data, "GIF")
        with self.assertRaisesRegex(InvalidPhoto, "Поддерживаются"):
            extract_metadata(data.getvalue(), "unsupported.gif")

    def test_byte_and_pixel_limits(self):
        data = (SAMPLES / "demo-exif.jpg").read_bytes()
        with patch("core.metadata.MAX_BYTES", len(data) - 1):
            with self.assertRaisesRegex(InvalidPhoto, "Размер файла"):
                extract_metadata(data, "size.jpg")
        with patch("core.metadata.MAX_PIXELS", 500_000):
            with self.assertRaisesRegex(InvalidPhoto, "Разрешение"):
                extract_metadata(data, "dimensions.jpg")

    def test_gps_validates_both_coordinates(self):
        gps = {1: b"S", 2: (12, 30, 0), 3: "E", 4: (180, 0, 0)}
        self.assertEqual(coordinates(gps), {"latitude": -12.5, "longitude": 180.0})
        for invalid in ({}, {**gps, 2: (float("nan"), 0, 0)}, {**gps, 4: (180, 0, 1)},
                        {**gps, 1: "O"}, {**gps, 2: (0, 60, 0)}):
            self.assertEqual(coordinates(invalid), {})

    def test_thumbnail_orientation_and_no_exif(self):
        exif = Image.Exif()
        exif[274] = 6
        source = BytesIO()
        Image.new("RGB", (60, 120)).save(source, "JPEG", exif=exif)
        result = extract_metadata(source.getvalue(), "orientation.jpg")
        with Image.open(BytesIO(base64.b64decode(result["preview_jpeg"]))) as preview:
            self.assertEqual(preview.size, (120, 60))
            self.assertEqual(len(preview.getexif()), 0)
        self.assertEqual((result["file"]["width"], result["file"]["height"]), (60, 120))

    def test_source_hash_is_preserved(self):
        path = SAMPLES / "demo-exif.jpg"
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        extract_metadata(path.read_bytes(), path.name)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)
