#!/usr/bin/env python3
"""
gen_icons.py
Generate PWA icons for 微雨窗前 weather app.
Requires: pip install Pillow
Usage:  python gen_icons.py
Output: icons/ folder with all required PWA icon sizes.
"""

from PIL import Image, ImageDraw, ImageFont
import math, os

SIZES = [72, 96, 128, 144, 152, 192, 384, 512]
OUT_DIR = os.path.join(os.path.dirname(__file__), "icons")
os.makedirs(OUT_DIR, exist_ok=True)

# ── colour palette ─────────────────────────────────────────────────────────────
SKY_TOP     = (15,  30,  70)   # deep midnight blue
SKY_BOT     = (30,  80, 150)   # horizon blue
RAIN_COLOR  = (160, 210, 255, 180)
CLOUD_COLOR = (200, 230, 255, 220)
GLOW_COLOR  = (100, 180, 255, 60)


def lerp_color(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def draw_icon(size: int) -> Image.Image:
    img  = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    s = size

    # ── background gradient (simulate with bands) ──────────────────────────────
    for y in range(s):
        t = y / s
        c = lerp_color(SKY_TOP, SKY_BOT, t)
        draw.line([(0, y), (s, y)], fill=c + (255,))

    # ── rounded rect clip ──────────────────────────────────────────────────────
    mask = Image.new("L", (s, s), 0)
    md   = ImageDraw.Draw(mask)
    r    = int(s * 0.22)
    md.rounded_rectangle([0, 0, s-1, s-1], radius=r, fill=255)
    img.putalpha(mask)
    draw = ImageDraw.Draw(img)   # redraw on top

    # ── soft glow circle center ────────────────────────────────────────────────
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    gd   = ImageDraw.Draw(glow)
    gx, gy, gr = s*0.5, s*0.38, s*0.32
    for i in range(12, 0, -1):
        alpha = int(40 * (i / 12))
        rr = int(gr * i / 12)
        gd.ellipse([gx-rr, gy-rr, gx+rr, gy+rr], fill=GLOW_COLOR[:3] + (alpha,))
    img = Image.alpha_composite(img, glow)
    draw = ImageDraw.Draw(img)

    # ── cloud body ────────────────────────────────────────────────────────────
    def cloud(cx, cy, w, h, alpha=220):
        cl = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        cd = ImageDraw.Draw(cl)
        color = CLOUD_COLOR[:3] + (alpha,)
        # three overlapping ellipses
        cd.ellipse([cx-w*0.5, cy-h*0.5, cx+w*0.5, cy+h*0.5], fill=color)
        cd.ellipse([cx-w*0.8, cy-h*0.3, cx+w*0.0, cy+h*0.6], fill=color)
        cd.ellipse([cx+w*0.0, cy-h*0.3, cx+w*0.8, cy+h*0.6], fill=color)
        # bottom fill
        cd.rectangle([cx-w*0.8, cy, cx+w*0.8, cy+h*0.6], fill=color)
        return cl

    cx, cy = s * 0.50, s * 0.32
    cw, ch = s * 0.55, s * 0.24
    img = Image.alpha_composite(img, cloud(cx, cy, cw, ch))
    draw = ImageDraw.Draw(img)

    # ── rain drops ────────────────────────────────────────────────────────────
    drops = [
        (0.30, 0.60), (0.42, 0.65), (0.54, 0.60),
        (0.66, 0.65), (0.36, 0.74), (0.48, 0.79),
        (0.60, 0.74),
    ]
    dw = max(2, int(s * 0.025))
    dh = max(4, int(s * 0.10))
    for dx, dy in drops:
        x, y = int(s * dx), int(s * dy)
        # teardrop shape via ellipse + triangle
        draw.ellipse([x - dw, y, x + dw, y + dw*2], fill=RAIN_COLOR)
        draw.polygon([(x, y - dh), (x - dw, y + dw), (x + dw, y + dw)], fill=RAIN_COLOR)

    # ── 微 character watermark (small, elegant) ───────────────────────────────
    text_size = max(10, int(s * 0.18))
    try:
        # try system CJK fonts
        for fp in [
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
            "/System/Library/Fonts/PingFang.ttc",
            "C:/Windows/Fonts/msyh.ttc",
        ]:
            if os.path.exists(fp):
                font = ImageFont.truetype(fp, text_size)
                break
        else:
            font = ImageFont.load_default()
    except Exception:
        font = ImageFont.load_default()

    tx, ty = int(s * 0.50), int(s * 0.82)
    # shadow
    draw.text((tx+1, ty+1), "微雨", font=font, fill=(0, 0, 0, 120), anchor="mm")
    draw.text((tx,   ty),   "微雨", font=font, fill=(220, 240, 255, 200), anchor="mm")

    # ── apply rounded mask again to keep corners clean ─────────────────────────
    final_mask = Image.new("L", (s, s), 0)
    fm = ImageDraw.Draw(final_mask)
    fm.rounded_rectangle([0, 0, s-1, s-1], radius=r, fill=255)
    # multiply existing alpha by mask
    r_ch, g_ch, b_ch, a_ch = img.split()
    new_a = Image.fromarray(
        __import__("numpy").minimum(
            __import__("numpy").array(a_ch),
            __import__("numpy").array(final_mask)
        ).astype("uint8")
    )
    img = Image.merge("RGBA", (r_ch, g_ch, b_ch, new_a))
    return img


if __name__ == "__main__":
    try:
        import numpy  # noqa: F401
    except ImportError:
        import subprocess, sys
        subprocess.check_call([sys.executable, "-m", "pip", "install", "numpy", "--quiet"])
        import numpy  # noqa: F401

    for size in SIZES:
        icon = draw_icon(size)
        path = os.path.join(OUT_DIR, f"icon-{size}x{size}.png")
        icon.save(path, "PNG")
        print(f"  ✓  {path}")

    # also save favicon.ico (32x32)
    fav = draw_icon(32)
    fav.save(os.path.join(OUT_DIR, "favicon.ico"), "ICO", sizes=[(32, 32)])
    print("  ✓  icons/favicon.ico")
    print("\n🎉 All icons generated successfully!")
