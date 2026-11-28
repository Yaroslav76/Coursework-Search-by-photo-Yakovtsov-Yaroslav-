"""Generate synthetic images for demonstrations. The EXIF values are fictional."""

from pathlib import Path
from random import Random

from PIL import Image, ImageDraw
from PIL.TiffImagePlugin import IFDRational

HERE = Path(__file__).resolve().parent


def landscape():
    width, height = 1200, 760
    image = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(image)
    for y in range(height):
        fraction = min(y / 500, 1)
        color = tuple(round(a + (b - a) * fraction)
                      for a, b in zip((37, 95, 145), (243, 161, 105)))
        draw.line((0, y, width, y), fill=color)
    draw.ellipse((815, 155, 957, 297), fill="#ffdd97")
    draw.polygon([(0, 480), (223, 196), (340, 358), (510, 144), (730, 394),
                  (940, 253), (1200, 480), (1200, 760), (0, 760)], fill="#6e7c9e")
    draw.polygon([(0, 516), (250, 290), (450, 467), (646, 270), (895, 475),
                  (1080, 356), (1200, 460), (1200, 760), (0, 760)], fill="#405c79")
    draw.polygon([(0, 478), (275, 508), (500, 479), (755, 496), (1200, 455),
                  (1200, 760), (0, 760)], fill="#346279")
    rng = Random(81)
    for y in range(493, 754, 4):
        for _ in range(5):
            x = rng.randrange(width)
            draw.line((x, y, x + rng.randrange(8, 80), y),
                      fill=rng.choice(["#3c6c80", "#497687", "#578091", "#68909e"]))
    draw.polygon([(0, 593), (245, 686), (455, 725), (760, 753), (1200, 722),
                  (1200, 760), (0, 760)], fill="#233d49")
    for x, y, scale in [(35, 650, 96), (90, 660, 112), (153, 684, 75), (248, 708, 55)]:
        draw.rectangle((x - 2, y - scale, x + 2, y + 6), fill="#192f37")
        for i in range(3):
            top = y - scale + i * scale // 5
            half = scale // 7 + i * 5
            draw.polygon([(x, top), (x - half, top + scale // 2),
                          (x + half, top + scale // 2)], fill="#192f37")
    return image


def main():
    image = landscape()
    exif = Image.Exif()
    exif[271] = "PhotoMeta Demo"
    exif[272] = "Sample Camera"
    exif[274] = 1
    exif[34665] = {
        36867: "2026:10:18 16:35:20",
        36881: "+03:00",
        33434: IFDRational(1, 125),
        33437: IFDRational(56, 10),
        34855: 200,
        37386: IFDRational(35),
        42036: "Demo 35 mm",
    }
    exif[34853] = {
        1: "N", 2: tuple(map(IFDRational, (0, 0, 0))),
        3: "W", 4: tuple(map(IFDRational, (25, 30, 0))),
    }
    image.save(HERE / "demo-exif.jpg", quality=91, exif=exif)
    image.resize((800, 507)).save(HERE / "demo-no-exif.png")


if __name__ == "__main__":
    main()
