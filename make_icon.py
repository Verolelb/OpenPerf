"""Builds openperf.ico (application icon) from the in-app design."""
from PIL import Image, ImageDraw

BG = "#0b0f16"

def make(size):
    k = 8  # supersampling
    s = size * k
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = int(s * 0.22)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=r, fill=BG)
    bars = (
        (0.22, 0.42, 0.78, (88, 166, 255)),
        (0.44, 0.24, 0.78, (188, 140, 255)),
        (0.66, 0.34, 0.78, (61, 220, 151)),
    )
    bw = int(s * 0.13)
    for xf, topf, botf, col in bars:
        x = int(s * xf)
        d.rounded_rectangle((x, int(s * topf), x + bw, int(s * botf)),
                            radius=int(bw * 0.3), fill=col)
    return im.resize((size, size), Image.LANCZOS)

sizes = [16, 24, 32, 48, 64, 128, 256]
imgs = [make(s) for s in sizes]
imgs[-1].save("openperf.ico", format="ICO", sizes=[(s, s) for s in sizes], append_images=imgs[:-1])
imgs[-1].save("openperf_icon.png")
print("openperf.ico written")
