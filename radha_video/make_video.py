"""Generate a seamlessly looping video: flowing colour gradient background
with "राधा राधा" text that has its own flowing gradient fill and soft glow."""
import subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, SECONDS = 1080, 1920, 30, 10
FONT = "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-Bold.ttf"
OUT = sys.argv[1] if len(sys.argv) > 1 else "radha_radha.mp4"
N = FPS * SECONDS

# ---- text mask (rendered once, proper Devanagari shaping via raqm) ----
font = ImageFont.truetype(FONT, 300, layout_engine=ImageFont.Layout.RAQM)
mask = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(mask)
stroke = Image.new("L", (W, H), 0)
ds = ImageDraw.Draw(stroke)
lines = ["राधा", "राधा"]
boxes = [d.textbbox((0, 0), l, font=font, language="hi") for l in lines]
heights = [b[3] - b[1] for b in boxes]
gap = 120
y = (H - (sum(heights) + gap)) // 2
for l, b, h in zip(lines, boxes, heights):
    x = (W - (b[2] - b[0])) // 2 - b[0]
    d.text((x, y - b[1]), l, font=font, fill=255, language="hi")
    ds.text((x, y - b[1]), l, font=font, fill=255, language="hi",
            stroke_width=14, stroke_fill=255)
    y += h + gap
m = np.asarray(mask, np.float32) / 255.0
glow = np.asarray(mask.filter(ImageFilter.GaussianBlur(28)), np.float32) / 255.0
glow = np.clip(glow * 1.8, 0, 1)
shadow = np.asarray(stroke.filter(ImageFilter.GaussianBlur(40)), np.float32) / 255.0
sm = np.asarray(stroke.filter(ImageFilter.GaussianBlur(1.5)), np.float32) / 255.0

# ---- coordinate grids (downscaled for speed, upscaled per frame) ----
s = 4
yy, xx = np.mgrid[0:H // s, 0:W // s].astype(np.float32)
xx /= (W // s); yy /= (H // s)
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
XX /= W; YY /= H

def hsv2rgb(h, sat, v):
    h = (h % 1.0) * 6
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    p, q, t = v * (1 - sat), v * (1 - sat * f), v * (1 - sat * (1 - f))
    r = np.choose(i, [v, q, p, p, t, v]); g = np.choose(i, [t, v, v, q, p, p])
    b = np.choose(i, [p, p, t, v, v, q])
    return np.stack([r, g, b], -1)

ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo",
    "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
    "-c:v", "libx264", "-preset", "medium", "-crf", "18",
    "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)

for k in range(N):
    p = 2 * np.pi * k / N  # loop phase
    # flowing background: layered sine waves drive the hue
    hue = (0.25 * np.sin(3.0 * xx + 2.0 * yy + p)
           + 0.20 * np.sin(4.0 * yy - 1.5 * xx - 2 * p)
           + 0.15 * np.sin(5.0 * (xx + yy) + p)
           + k / N)
    bg = hsv2rgb(hue, 0.65, 0.95)
    bg = np.asarray(Image.fromarray((bg * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR),
                    np.float32) / 255.0
    # text fill: warm golden-pink gradient sweeping diagonally
    th = 0.08 + 0.10 * np.sin(6.0 * (XX + YY) - 2 * p) + 0.5 * (k / N) * 0  # saffron→pink
    tfill = hsv2rgb(th - 0.05, 0.35, 1.0)
    shine = 0.5 + 0.5 * np.sin(8.0 * (XX - YY) + 2 * p)
    tfill = tfill * (0.85 + 0.15 * shine[..., None])
    # composite: darken shadow, white glow, gradient text
    img = bg * (1 - 0.55 * shadow[..., None])
    outline = np.array([0.35, 0.05, 0.25], np.float32)  # deep maroon outline
    img = img * (1 - sm[..., None]) + outline * sm[..., None]
    img = img * (1 - m[..., None]) + tfill * m[..., None]
    ff.stdin.write((np.clip(img, 0, 1) * 255).astype(np.uint8).tobytes())
    if k % 60 == 0: print(f"frame {k}/{N}", flush=True)

ff.stdin.close(); ff.wait()
print("wrote", OUT)
