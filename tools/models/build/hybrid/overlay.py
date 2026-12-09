"""Draw the analytic surface's feature lines over the calibrated reference images (no Blender needed)."""
import sys, json, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/965921153915/scratchpad/models/hybrid/build')
from PIL import Image, ImageDraw
import surf
R = '/tmp/claude-0/s/965921153915/scratchpad/models/hybrid/ref/'
OUT = '/tmp/claude-0/s/965921153915/scratchpad/models/hybrid/tmp/'
cal = json.load(open(R + 'cal.json'))
ZS = 0.9855          # side image is 1.5 % tall
FY = 1 / 0.975       # front image is 2.5 % wide
TX, TX0, TY = 1 / 1.045, 0.02, 1 / 0.989   # top image: x compressed

def to_px(view, P):
    c = cal[view]; p = c['ppm']
    if view == 'side':  return np.stack([c['cx'] + P[:, 0] * p, c['ground'] - P[:, 2] / ZS * p], -1)
    if view == 'top':   return np.stack([c['cx'] + (P[:, 0] * TX + TX0) * p, c['cy'] - P[:, 1] * TY * p], -1)
    if view == 'front': return np.stack([c['cx'] - P[:, 1] * FY * p, c['ground'] - P[:, 2] * p], -1)
    if view == 'rear':  return np.stack([c['cx'] + P[:, 1] * p, c['ground'] - P[:, 2] * p], -1)

def main(extra=None, tag=''):
    S = surf.Surface()
    G, U, Sg = S.grid(700, 281)
    N = S.normal(U.ravel(), Sg.ravel()).reshape(G.shape)
    for view in ('side', 'top', 'front', 'rear'):
        im = Image.open(R + cal[view]['file']).convert('RGB'); d = ImageDraw.Draw(im)
        def line(P, col, w=3):
            q = to_px(view, P); d.line([tuple(a) for a in q], fill=col, width=w)
        # iso-s feature lines
        ss = np.linspace(0, 1, 281)
        for sv, col in ((0, (255, 0, 0)), (S.S_M, (255, 128, 0)), (S.S_H, (200, 200, 0)), (S.S_B, (0, 200, 0)),
                        (S.S_R, (0, 160, 255)), (1.0, (255, 0, 255))):
            j = int(round(sv * 280)); line(G[:, j], col)
        if view in ('front', 'rear'):
            xs = [2.25, 2.1, 1.8, 1.32, 0.8, 0.3, -0.3, -1.0] if view == 'front' else [-2.27, -2.2, -2.0, -1.7, -1.43, -1.0, -0.3]
            for x in xs:
                u = float(surf.u_of_x(x)); P = S(np.full(281, u), ss); line(P, (0, 0, 0), 2)
                if view == 'front': line(P * np.array([1, -1, 1]), (0, 0, 0), 2)
                else: line(P * np.array([1, -1, 1]), (0, 0, 0), 2)
        # silhouette: sign change of the normal component along the view direction
        ax = {'side': 1, 'top': 2, 'front': 0, 'rear': 0}[view]
        nv = N[..., ax] * (-1 if view == 'rear' else 1)
        sil = (nv[:-1, :-1] > 0) != (nv[1:, 1:] > 0)
        pts = G[:-1, :-1][sil]
        q = to_px(view, pts)
        for a in q: d.point(tuple(a), fill=(0, 255, 255))
        if view in ('front', 'rear', 'top'):
            q = to_px(view, pts * np.array([1, -1, 1]))
            for a in q: d.point(tuple(a), fill=(0, 255, 255))
        if extra: extra(view, d, to_px)
        im.thumbnail((1500, 1500)); im.save(OUT + f'ov_{view}{tag}.jpg', quality=85)
    return S

if __name__ == '__main__':
    S = main()
    for x in (2.29, 2.2, 1.8, 1.32, 0.3, -1.0, -2.0, -2.28):
        u = float(surf.u_of_x(x)); i = int(round(u * (surf.NU - 1)))
        print(x, 'w', round(float(S.w[i]), 3), 'zt', round(float(S.zt[i]), 3), 'zb', round(float(S.zb[i]), 3))
