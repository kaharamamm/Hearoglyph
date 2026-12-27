"""Makes assets/hearoglyph.ico and the PNGs from icon/hearoglyph-master.png."""
import io, struct
from pathlib import Path
from PIL import Image, ImageDraw
R = Path(__file__).resolve().parent.parent; A = R / "assets"
m = Image.open(R / "icon/hearoglyph-master.png").convert("RGBA")
m = m.crop(m.getchannel("A").point(lambda v: 255 * (v > 40)).getbbox()).resize((1024, 1024), Image.LANCZOS)
def tile(im):  # a clean rounded edge at every size
    mask = Image.new("L", (1024, 1024)); ImageDraw.Draw(mask).rounded_rectangle((6, 6, 1017, 1017), 225, fill=255)
    solid = Image.new("RGBA", im.size, im.getpixel((512, 40))[:3] + (255,)); solid.alpha_composite(im); solid.putalpha(mask); return solid
big = tile(m)
small = tile(m.crop((112, 40, 1000 - 40, 40 + 848)).resize((1024, 1024), Image.LANCZOS))  # the ear larger, for 24 pixels and less
big.save(A / "hearoglyph-1024.png")
sizes, head, body = (16, 20, 24, 32, 48, 64, 128, 256), b"", b""
for s in sizes:
    im = (small if s <= 24 else big).resize((s, s), Image.LANCZOS); b = io.BytesIO(); im.save(b, "PNG"); b = b.getvalue()
    (A / f"icon-{s}.png").write_bytes(b)
    head += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(b), 6 + 16 * len(sizes) + len(body)); body += b
(A / "hearoglyph.ico").write_bytes(struct.pack("<HHH", 0, 1, len(sizes)) + head + body)
