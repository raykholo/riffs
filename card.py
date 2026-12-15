"""The page's own social card (_site/og.png, 1200x630): the title, a count, and a mosaic of the riffs' pictures."""
import io, os, urllib.request
from PIL import Image, ImageDraw, ImageFont, ImageOps

W, H = 1200, 630
BG, INK, MUTED, ACCENT = (20, 20, 22), (236, 236, 239), (163, 163, 171), (107, 155, 255)
FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/google-noto-vf/NotoSans[wght].ttf"]


def font(size, bold=True):
    for f in FONTS:
        if os.path.exists(f):
            ft = ImageFont.truetype(f, size)
            try:
                ft.set_variation_by_name("Bold" if bold else "Regular")
            except Exception:
                pass
            return ft
    return ImageFont.load_default(size)


def fetch(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "riffs-page"})
        with urllib.request.urlopen(req, timeout=30) as r:
            im = Image.open(io.BytesIO(r.read()))
            im.seek(0)
            return im.convert("RGB")
    except Exception:
        return None


def make(cards, title, subtitle, out):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    # mosaic on the right: 2 columns x 3 rows of the riffs' pictures
    pics = [p for p in (fetch(c["img"]) for c in cards if c.get("img")) if p][:6]
    tw, th, gap, x0, y0 = 250, 180, 14, W - 2 * 250 - 14 - 40, 40
    for i, p in enumerate(pics):
        tile = ImageOps.pad(p, (tw, th), Image.LANCZOS, color=(38, 38, 42))
        mask = Image.new("L", (tw, th), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, tw - 1, th - 1), 14, fill=255)
        im.paste(tile, (x0 + (i % 2) * (tw + gap), y0 + (i // 2) * (th + gap)), mask)
    # text on the left
    d.rectangle((60, 150, 72, 330), fill=ACCENT)
    y = 140
    for line in title.split(" ", 1):
        d.text((96, y), line, font=font(84), fill=INK)
        y += 100
    words, line, y = subtitle.split(), "", 350
    for w in words:   # wrap the subtitle to the text column, clear of the mosaic
        if line and d.textlength(line + " " + w, font=font(32, False)) > x0 - 96 - 30:
            d.text((96, y), line, font=font(32, False), fill=MUTED)
            line, y = w, y + 44
        else:
            line = (line + " " + w).strip()
    d.text((96, y), line, font=font(32, False), fill=MUTED)
    d.text((96, 540), "raykholo.github.io/riffs", font=font(28, False), fill=MUTED)
    im.save(out, optimize=True)
