"""Plot cut lines in chart space (zoom box a0 a1 v0 v1) to tmp/chart.png"""
import sys, numpy as np, core, body
from PIL import Image, ImageDraw
import colorsys
sk = core.Skin()
C = body.build_cuts(sk)
a0, a1, v0, v1 = [float(x) for x in sys.argv[1:5]]
W = 1200; H = int(W * (v1 - v0) / (a1 - a0))
im = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(im)
px = lambda p: ((p[:, 0] - a0) / (a1 - a0) * W, H - (p[:, 1] - v0) / (v1 - v0) * H)
for i, (k, v) in enumerate(C.lines.items()):
    col = tuple(int(255 * c) for c in colorsys.hsv_to_rgb((i * 0.37) % 1, 1, 0.8))
    x, y = px(v); d.line(list(zip(x, y)), fill=col, width=2)
    m = (x > 0) & (x < W) & (y > 0) & (y < H)
    if m.any(): j = np.where(m)[0][len(np.where(m)[0]) // 2]; d.text((x[j], y[j]), k, fill=col)
im.save('/tmp/claude-0/s/965921153915/scratchpad/models/kei/tmp/chart.png')
print(sk.A1, sk.V1)
