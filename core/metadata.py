"""Read image properties and selected EXIF tags without altering the source."""

import base64
import math
from contextlib import contextmanager
from io import BytesIO

from PIL import ExifTags, Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 24 * 1024 * 1024
MAX_PIXELS = 25_000_000
FORMATS = ("JPEG", "PNG", "WEBP")
# The final item identifies the Exif IFD for tags conventionally stored there.
PHOTO_TAGS = (
    (271, "Make", "Производитель", False),
    (272, "Model", "Модель камеры", False),
    (36867, "DateTimeOriginal", "Дата съёмки", True),
    (36881, "OffsetTimeOriginal", "Смещение от UTC", True),
    (33434, "ExposureTime", "Выдержка, с", True),
    (33437, "FNumber", "Диафрагма", True),
    (34855, "ISOSpeedRatings", "ISO", True),
    (37386, "FocalLength", "Фокусное расстояние, мм", True),
    (274, "Orientation", "Ориентация", False),
    (42036, "LensModel", "Объектив", True),
)


class InvalidPhoto(ValueError):
    """An input error that can be presented to the user."""


def coordinates(gps):
    def axis(values, ref, positive, negative, maximum):
        if isinstance(ref, bytes):
            ref = ref.decode("ascii")
        if ref not in (positive, negative):
            raise ValueError("Unknown hemisphere")
        degrees, minutes, seconds = map(float, values)
        if not all(math.isfinite(part) for part in (degrees, minutes, seconds)):
            raise ValueError("Infinite coordinate component")
        if not (0 <= degrees <= maximum and 0 <= minutes < 60 and 0 <= seconds < 60):
            raise ValueError("Invalid coordinate component")
        value = degrees + minutes / 60 + seconds / 3600
        if value > maximum:
            raise ValueError("Coordinate outside axis")
        return round(value if ref == positive else -value, 6)

    try:
        return {
            "latitude": axis(gps[2], gps[1], "N", "S", 90),
            "longitude": axis(gps[4], gps[3], "E", "W", 180),
        }
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError):
        return {}


def display_value(value, *, as_fraction=False):
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    if hasattr(value, "denominator"):
        if value.denominator == 0:
            return ""
        if as_fraction and value.denominator != 1:
            return f"{value.numerator}/{value.denominator}"
    return "".join(char for char in str(value) if char.isprintable()).strip()[:300]


def thumbnail(image):
    was_oriented = ImageOps.exif_transpose(image)
    was_oriented.thumbnail((720, 440))
    if was_oriented.has_transparency_data:
        foreground = was_oriented.convert("RGBA")
        preview = Image.new("RGB", foreground.size, "#f3f6f8")
        preview.paste(foreground, mask=foreground.getchannel("A"))
    else:
        preview = was_oriented.convert("RGB")
    output = BytesIO()
    preview.save(output, "JPEG", quality=82)
    return base64.b64encode(output.getvalue()).decode("ascii")


@contextmanager
def open_photo(data):
    if not data:
        raise InvalidPhoto("Файл пуст.")
    if len(data) > MAX_BYTES:
        raise InvalidPhoto("Размер файла превышает 24 МиБ.")

    try:
        with Image.open(BytesIO(data)) as image:
            if image.format not in FORMATS:
                raise InvalidPhoto("Поддерживаются изображения JPEG, PNG и WebP.")
            width, height = image.size
            if width * height > MAX_PIXELS:
                raise InvalidPhoto("Разрешение изображения превышает 25 мегапикселей.")
            image.load()
            yield image
    except InvalidPhoto:
        raise
    except Image.DecompressionBombError as exc:
        raise InvalidPhoto("Разрешение изображения превышает 25 мегапикселей.") from exc
    except UnidentifiedImageError as exc:
        raise InvalidPhoto("Файл не распознан. Выберите исправное фото JPEG, PNG или WebP.") from exc
    except (OSError, ValueError, TypeError, OverflowError, SyntaxError) as exc:
        raise InvalidPhoto("Не удалось прочитать изображение или его метаданные.") from exc


def extract_metadata(data, name):
    with open_photo(data) as image:
        width, height = image.size
        exif = image.getexif()
        photo_ifd = exif.get_ifd(ExifTags.IFD.Exif) if exif else {}
        fields = []
        for tag, key, label, nested in PHOTO_TAGS:
            source = photo_ifd if nested else exif
            value = source.get(tag, exif.get(tag))
            if value is not None and (formatted := display_value(value, as_fraction=key == "ExposureTime")):
                fields.append({"key": key, "label": label, "value": formatted})
        gps = coordinates(exif.get_ifd(ExifTags.IFD.GPSInfo)) if exif else {}
        return {
            "file": {
                "name": name, "format": image.format, "width": width,
                "height": height, "size_bytes": len(data), "color_mode": image.mode,
            },
            "exif_present": bool(exif),
            "exif": fields,
            "gps": gps,
            "preview_jpeg": thumbnail(image),
        }
