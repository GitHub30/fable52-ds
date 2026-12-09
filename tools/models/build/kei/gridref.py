"""Metric grid crops of the calibrated kei side reference (x forward to the right, z up)."""
import sys, json, numpy as np
from PIL import Image, ImageDraw
R = '/tmp/claude-0/s/965921153915/scratchpad/models/kei/ref/'; OUT = '/tmp/claude-0/s/965921153915/scratchpad/models/kei/tmp/'
cal = json.load(open(R + 'cal.json'))
def px(x, z, c=cal['side']): return (c['cx'] + x * c['ppm'], c['ground'] - z * c['ppm'])
def grid(a0, a1, b0, b1, name, step=0.05, zoom=1200):
    im = Image.open(R + 'side.png').convert('RGB'); d = ImageDraw.Draw(im)
    for i in range(int(round((a1 - a0) / step)) + 1):
        a = a0 + i * step; maj = abs(a * 10 - round(a * 10)) < 1e-6
        d.line([px(a, b0), px(a, b1)], fill=(255, 0, 0) if maj else (255, 170, 170), width=2 if maj else 1)
        if maj: d.text(px(a, b1), f'{a:.1f}', fill=(200, 0, 0))
    for j in range(int(round((b1 - b0) / step)) + 1):
        b = b0 + j * step; maj = abs(b * 10 - round(b * 10)) < 1e-6
        d.line([px(a0, b), px(a1, b)], fill=(0, 0, 255) if maj else (170, 170, 255), width=2 if maj else 1)
        if maj: d.text(px(a0, b), f'{b:.1f}', fill=(0, 0, 200))
    p0 = px(a0, b1); p1 = px(a1, b0)
    c = im.crop((int(p0[0]) - 30, int(p0[1]) - 20, int(p1[0]) + 10, int(p1[1]) + 10))
    s = zoom / max(c.size); c = c.resize((int(c.size[0] * s), int(c.size[1] * s)), Image.LANCZOS)
    c.save(OUT + name, quality=88); print(name, c.size)
if __name__ == '__main__':
    grid(0.5, 1.75, 0.0, 1.8, 'g_side_f.jpg')
    grid(-0.6, 0.7, 0.0, 1.8, 'g_side_m.jpg')
    grid(-1.75, -0.5, 0.0, 1.8, 'g_side_r.jpg')

def gridfr(view, a0, a1, b0, b1, name, step=0.05, zoom=1200):
    """front/rear: a = car y (front: image right = +y; rear: image left = +y), b = z."""
    c = cal[view]
    sgn = 1 if view == 'front' else -1
    def P(a, b): return (c['cx'] + sgn * a * c['ppm'], c['ground'] - b * c['ppm_v'])
    im = Image.open(R + c['file']).convert('RGB'); d = ImageDraw.Draw(im)
    for i in range(int(round((a1 - a0) / step)) + 1):
        a = a0 + i * step; maj = abs(a * 10 - round(a * 10)) < 1e-6
        d.line([P(a, b0), P(a, b1)], fill=(255, 0, 0) if maj else (255, 170, 170), width=2 if maj else 1)
        if maj: d.text(P(a, b1), f'{a:.1f}', fill=(200, 0, 0))
    for j in range(int(round((b1 - b0) / step)) + 1):
        b = b0 + j * step; maj = abs(b * 10 - round(b * 10)) < 1e-6
        d.line([P(a0, b), P(a1, b)], fill=(0, 0, 255) if maj else (170, 170, 255), width=2 if maj else 1)
        if maj: d.text(P(a0, b), f'{b:.1f}', fill=(0, 0, 200))
    xs = sorted([P(a0, b0)[0], P(a1, b0)[0]]); ys = sorted([P(a0, b0)[1], P(a0, b1)[1]])
    cimg = im.crop((int(xs[0]) - 30, int(ys[0]) - 20, int(xs[1]) + 10, int(ys[1]) + 10))
    s = zoom / max(cimg.size); cimg = cimg.resize((int(cimg.size[0] * s), int(cimg.size[1] * s)), Image.LANCZOS)
    cimg.save(OUT + name, quality=88); print(name, cimg.size)
