"""Turn three clean samples into six rougher photos in samples/hard/."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
# source, name, rotation in degrees, blur, shadow strength (0-255)
PHOTOS = [
    ("1_clean", "tilted", 4, 1.5, 190),
    ("1_clean", "very_tilted", -12, 1.8, 120),
    ("2_wrong_total", "blurry", -8, 2.0, 150),
    ("2_wrong_total", "sideways", 90, 1.0, 100),
    ("5_wrong_tax_type", "very_blurry", 3, 2.4, 170),
    ("5_wrong_tax_type", "upside_down", 180, 1.0, 100),
]

(HERE / "hard").mkdir(exist_ok=True)
for source, name, angle, blur, shadow in PHOTOS:
    page = Image.open(HERE / f"{source}.png").convert("RGBA").rotate(angle, expand=True, resample=Image.BICUBIC)
    photo = Image.new("RGBA", (page.width + 60, page.height + 60), "#6b5138")
    photo.alpha_composite(page, (30, 30))
    w, h = photo.size
    shade = Image.new("L", photo.size, 0)
    ImageDraw.Draw(shade).polygon([(w * 0.45, 0), (w, 0), (w, h), (w * 0.2, h)], fill=shadow)
    photo.paste("#1a1410", (0, 0), shade.filter(ImageFilter.GaussianBlur(40)))
    photo.convert("RGB").filter(ImageFilter.GaussianBlur(blur)).save(HERE / "hard" / f"{source}__{name}.png")
