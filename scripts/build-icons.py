"""Generate the full favicon set from one square source PNG and wire it into every page.
Usage: python scripts/build-icons.py [source.png] [version]
Defaults: public/logo.png and today's version tag. Safe to re-run."""
import re
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PUB = ROOT / "public"
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else PUB / "logo.png"
VER = sys.argv[2] if len(sys.argv) > 2 else "20261202"

img = Image.open(SRC).convert("RGBA")
assert img.width == img.height and img.width >= 512, "source must be a square PNG of at least 512px"
if SRC.resolve() != (PUB / "logo.png").resolve():
    img.resize((1200, 1200), Image.LANCZOS).save(PUB / "logo.png")
for size, name in [(32, "favicon-32.png"), (48, "favicon-48.png"), (96, "favicon-96.png"), (192, "icon-192.png"), (512, "icon-512.png"), (180, "apple-touch-icon.png")]:
    img.resize((size, size), Image.LANCZOS).save(PUB / name, optimize=True)
img.resize((256, 256), Image.LANCZOS).save(PUB / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])

TAGS = (
    f'<link rel="icon" href="/favicon.ico?v={VER}" sizes="any">'
    f'<link rel="icon" href="/favicon.svg?v={VER}" type="image/svg+xml">'
    f'<link rel="icon" href="/favicon-48.png?v={VER}" type="image/png" sizes="48x48">'
    f'<link rel="icon" href="/favicon-96.png?v={VER}" type="image/png" sizes="96x96">'
    f'<link rel="icon" href="/icon-192.png?v={VER}" type="image/png" sizes="192x192">'
    f'<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png?v={VER}">'
)
ICON_RE = re.compile(r'(?:<link rel="(?:icon|apple-touch-icon|shortcut icon)"[^>]*>)+')

files = list(PUB.rglob("*.html")) + [ROOT / "story-machine" / "index.html", ROOT / "index.html"]
changed = 0
for f in files:
    t = f.read_text(encoding="utf-8")
    n = ICON_RE.sub(TAGS, t, count=1)
    # Google wants a raster, square organisation logo of at least 112px.
    n = n.replace('"logo":"https://shortclipr.com/logo.svg"', '"logo":"https://shortclipr.com/logo.png"')
    if n != t:
        f.write_text(n, encoding="utf-8")
        changed += 1
print(f"Icons generated from {SRC.name}; updated {changed} pages.")
