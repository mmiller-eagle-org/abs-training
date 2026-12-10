"""Newsroom hero banner: makes the web sizes from one master image.

    python scripts/newsroom_hero.py <master image>

The master should be 3840 x 1440 px (8:3), sRGB, with no text in it (see "Newsroom" in PROJECT-NOTES.md for the
safe area). Other sizes work: the image is scaled and centre-cropped to 8:3 first. Writes
assets/images/newsroom/hero-{768,1280,1920,2560}.jpg and .webp, which /newsroom/ uses via _includes/training-picture.html.
Needs Pillow (pip install pillow).
"""
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'images', 'newsroom')
WIDTHS = (768, 1280, 1920, 2560)
RATIO = 8 / 3


def main(path):
    img = Image.open(path).convert('RGB')
    w, h = img.size
    if w / h > RATIO:
        cw = round(h * RATIO)
        img = img.crop(((w - cw) // 2, 0, (w - cw) // 2 + cw, h))
    else:
        ch = round(w / RATIO)
        img = img.crop((0, (h - ch) // 2, w, (h - ch) // 2 + ch))
    if img.width < 2560:
        print('NOTE: the master is %dpx wide; 3840px (at least 2560px) keeps it sharp on large screens' % img.width)
    os.makedirs(OUT, exist_ok=True)
    for width in WIDTHS:
        size = (width, round(width / RATIO))
        out = img.resize(size, Image.LANCZOS)
        out.save(os.path.join(OUT, 'hero-%d.jpg' % width), 'JPEG', quality=80, optimize=True, progressive=True)
        out.save(os.path.join(OUT, 'hero-%d.webp' % width), 'WEBP', quality=78, method=6)
        print('hero-%d: %dx%d' % (width, size[0], size[1]))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
