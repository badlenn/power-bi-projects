"""Trim, resize and encode bank logos.

python -I process.py <download_dir> <out_json> <sheet_png>
Each logo: flattened on its own background colour (taken from the corners), trimmed to the
drawing, padded, fitted into a 200x64 box (shown at 100x32), encoded as WebP, written as a data URI.
"""
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

src, out_json, sheet = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
BOX = (200, 64)
logos, tiles = {}, []
for f in sorted(src.iterdir()):
    im = Image.open(f)
    im.load()
    rgba = im.convert("RGBA")
    # transparent PNGs go on white, as the tile behind them is white
    flat = Image.new("RGB", rgba.size, (255, 255, 255))
    flat.paste(rgba, mask=rgba.split()[3])
    w, h = flat.size
    corners = [flat.getpixel(p) for p in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]]
    bg = max(set(corners), key=corners.count)
    diff = ImageChops.difference(flat, Image.new("RGB", flat.size, bg)).convert("L").point(lambda v: 255 if v > 28 else 0)
    box = diff.getbbox() or (0, 0, w, h)
    pad = max(4, int(0.06 * (box[3] - box[1])))
    box = (max(0, box[0] - pad), max(0, box[1] - pad), min(w, box[2] + pad), min(h, box[3] + pad))
    crop = flat.crop(box)
    crop.thumbnail(BOX, Image.LANCZOS)
    buf = io.BytesIO()
    crop.save(buf, "WEBP", quality=88, method=6)
    logos[f.stem] = {"uri": "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode(),
                     "bg": "#%02x%02x%02x" % bg[:3], "w": crop.size[0], "h": crop.size[1]}
    tiles.append((f.stem, crop, bg))
out_json.write_text(json.dumps(logos, ensure_ascii=False), encoding="utf-8")
total = sum(len(v["uri"]) for v in logos.values())
print(f"{len(logos)} logos, {total // 1024} KB as data URIs")

cols, cw, ch = 4, 230, 96
sheet_im = Image.new("RGB", (cols * cw, ((len(tiles) + cols - 1) // cols) * ch), (24, 26, 40))
d = ImageDraw.Draw(sheet_im)
for i, (name, im, bg) in enumerate(tiles):
    x, y = (i % cols) * cw, (i // cols) * ch
    d.rectangle([x + 10, y + 8, x + 10 + 208, y + 8 + 70], fill=bg[:3])
    sheet_im.paste(im, (x + 14 + (200 - im.size[0]) // 2, y + 11 + (64 - im.size[1]) // 2))
    d.text((x + 12, y + 80), name, fill=(220, 220, 220))
sheet_im.save(sheet)
