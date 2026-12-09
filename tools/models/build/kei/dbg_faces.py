"""Debug: draw the named faces (lifted to 3D) over the kei reference views."""
import sys, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/965921153915/scratchpad/models/kei/build')
import bpy, surf, core, body, overlay as ov
from PIL import Image, ImageDraw
import colorsys
sk = core.Skin()
C, named, rest = body.build_faces(sk)
polys = {}
for i, (name, f) in enumerate(named.items()):
    ring = np.asarray(f.exterior.coords)
    polys[name] = sk.P(np.clip(sk.unchart(ring), 0, 1))
for view in ('side', 'front', 'rear'):
    im = Image.open(ov.R + ov.cal[view]['file']).convert('RGB'); d = ImageDraw.Draw(im)
    for i, (name, P) in enumerate(polys.items()):
        col = tuple(int(255 * c) for c in colorsys.hsv_to_rgb((i * 0.37) % 1, 1, 0.9))
        N = sk.N(np.clip(sk.unchart(np.asarray(named[name].exterior.coords)), 0, 1))
        ax = {'side': 1, 'front': 0, 'rear': 0}[view]; sgn = -1 if view == 'rear' else 1
        vis = N[:, ax] * sgn > -0.05
        for Q in ([P] if view == 'side' else [P, P * np.array([1, -1, 1])]):
            q = ov.to_px(view, Q)
            for k in range(len(q) - 1):
                if vis[k] and vis[k + 1]: d.line([tuple(q[k]), tuple(q[k + 1])], fill=col, width=3)
    for f in rest:
        ring = np.asarray(f.exterior.coords); P = sk.P(np.clip(sk.unchart(ring), 0, 1))
        q = ov.to_px(view, P); d.line([tuple(a) for a in q], fill=(255, 0, 255), width=6)
    im.thumbnail((1500, 1500)); im.save(ov.OUT + f'faces_{view}.jpg', quality=85)
print('ok')
