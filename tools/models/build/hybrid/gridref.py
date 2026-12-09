"""Make metric-grid crops of a reference view for reading coordinates."""
import sys, json, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/965921153915/scratchpad/models/hybrid/build')
from PIL import Image, ImageDraw
import overlay as ov
R = ov.R; OUT = ov.OUT
def grid(view, a0, a1, b0, b1, name, step=0.1, zoom=1200):
    """a = horizontal car coordinate (x for side/top, y for front/rear), b = vertical (z, or y for top)."""
    im = Image.open(R + ov.cal[view]['file']).convert('RGB'); d = ImageDraw.Draw(im)
    def P(a, b):
        if view == 'side': p = np.array([[a, 0, b]])
        elif view == 'top': p = np.array([[a, b, 0]])
        else: p = np.array([[0, a, b]])
        return tuple(ov.to_px(view, p)[0])
    na = int(round((a1 - a0) / step)); nb = int(round((b1 - b0) / step))
    for i in range(na + 1):
        a = a0 + i * step; maj = abs(round(a * 10) % 5) < 1e-6 if step >= 0.1 else abs(round(a * 100) % 10) < 1e-6
        d.line([P(a, b0), P(a, b1)], fill=(255, 0, 0) if maj else (255, 150, 150), width=2 if maj else 1)
        if maj: d.text(P(a, b1), f'{a:.1f}', fill=(200, 0, 0))
    for j in range(nb + 1):
        b = b0 + j * step; maj = abs(round(b * 10) % 5) < 1e-6 if step >= 0.1 else abs(round(b * 100) % 10) < 1e-6
        d.line([P(a0, b), P(a1, b)], fill=(0, 0, 255) if maj else (150, 150, 255), width=2 if maj else 1)
        if maj: d.text(P(a0, b), f'{b:.1f}', fill=(0, 0, 200))
    p0 = P(a0, b1); p1 = P(a1, b0)
    box = (int(min(p0[0], p1[0])) - 30, int(min(p0[1], p1[1])) - 20, int(max(p0[0], p1[0])) + 10, int(max(p0[1], p1[1])) + 10)
    c = im.crop(box); s = zoom / max(c.size); c = c.resize((int(c.size[0] * s), int(c.size[1] * s)), Image.LANCZOS)
    c.save(OUT + name, quality=88); print(name, c.size)
if __name__ == '__main__':
    grid('side', 0.9, 2.35, 0.1, 1.2, 'g_side_f.jpg')
    grid('side', -0.5, 1.2, 0.1, 1.5, 'g_side_m.jpg')
    grid('side', -1.7, -0.3, 0.1, 1.5, 'g_side_m2.jpg')
    grid('side', -2.35, -1.3, 0.1, 1.5, 'g_side_r.jpg')
