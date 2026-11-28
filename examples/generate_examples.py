"""Generate synthetic photos without using any personal images or recordings."""

from pathlib import Path

from PIL import Image, ImageDraw
from PIL.TiffImagePlugin import IFDRational


def create_examples(folder):
    folder.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (1200, 700))
    draw = ImageDraw.Draw(image)
    for y in range(700):
        draw.line((0, y, 1200, y), (89 + y // 6, 153 + y // 9, 181 + y // 12))
    draw.ellipse((800, 84, 930, 214), fill="#ffe7ab")
    draw.polygon([(0, 449), (290, 165), (485, 359), (698, 123), (990, 365), (1200, 236), (1200, 700), (0, 700)], fill="#46677d")
    draw.polygon([(184, 268), (290, 165), (381, 255), (330, 237), (285, 254), (249, 238)], fill="#d9e8ee")
    draw.polygon([(550, 285), (698, 123), (842, 241), (777, 216), (714, 236), (682, 199), (628, 251)], fill="#e8eef2")
    draw.polygon([(0, 406), (244, 381), (519, 476), (757, 389), (1200, 420), (1200, 700), (0, 700)], fill="#164a55")
    draw.polygon([(0, 526), (255, 484), (542, 526), (845, 465), (1200, 531), (1200, 700), (0, 700)], fill="#438b89")
    draw.polygon([(0, 605), (202, 560), (483, 583), (743, 598), (978, 561), (1200, 606), (1200, 700), (0, 700)], fill="#224e57")
    exif = Image.Exif()
    exif[271] = "PhotoMeta Demo"
    exif[272] = "Demo Camera 01"
    exif[274] = 1
    exif[34665] = {
        36867: "2026:10:24 14:35:20",
        36881: "+00:00",
        33434: IFDRational(1, 250),
        33437: IFDRational(28, 10),
        34855: 200,
        37386: IFDRational(35, 1),
        42036: "Demo 35 mm",
    }
    # Integer zero degrees and minutes with fractional seconds represent neither
    # a user's home nor a camera location.
    exif[34853] = {
        1: "N", 2: (IFDRational(0), IFDRational(7), IFDRational(30)),
        3: "W", 4: (IFDRational(0), IFDRational(15), IFDRational(0)),
    }
    image.save(folder / "demo_exif.jpg", quality=92, exif=exif)
    image.save(folder / "demo_plain.png")
    image.resize((640, 373)).save(folder / "demo_exif.webp", exif=exif)
    (folder / "demo_broken.jpg").write_bytes(b"PhotoMeta invalid image fixture\n")


if __name__ == "__main__":
    create_examples(Path(__file__).resolve().parent)
