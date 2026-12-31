"""Puts the latest snapshot run on contact sheets, PROJECT/shots-1.jpg and on; each still carries its edit second."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

project = Path(sys.argv[1]).resolve()
latest = max((project / ".hyperframes/artifacts/snapshots").iterdir(), key=lambda x: x.stat().st_mtime)
frames = sorted(latest.glob("frame-*.png"))
w, h = Image.open(frames[0]).size
cols, rows = (3, 4) if w > h else (5, 2)           # as many as can still be read on one sheet
W = 1920 // cols
H = W * h // w
font = ImageFont.load_default(22)
for old in project.glob("shots-*.jpg"):
    old.unlink()
for page, k in enumerate(range(0, len(frames), cols * rows), 1):
    part = frames[k:k + cols * rows]
    sheet = Image.new("RGB", (W * min(cols, len(part)), H * -(-len(part) // cols)))
    draw = ImageDraw.Draw(sheet)
    for i, f in enumerate(part):
        x, y = i % cols * W, i // cols * H
        sheet.paste(Image.open(f).convert("RGB").resize((W, H)), (x, y))
        draw.text((x + 8, y + 5), f.stem.split("-at-")[-1], fill="yellow", stroke_width=3, stroke_fill="black", font=font)
    sheet.save(project / f"shots-{page}.jpg", quality=88)
    print(project / f"shots-{page}.jpg")
