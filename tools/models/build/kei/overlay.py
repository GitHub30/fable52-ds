"""Draw the analytic surface's feature lines over the calibrated kei reference images (no Blender needed)."""
import sys, json, numpy as np
sys.path.insert(0, '/tmp/claude-0/s/965921153915/scratchpad/models/kei/build')
from PIL import Image, ImageDraw
import surf
R = '/tmp/claude-0/s/965921153915/scratchpad/models/kei/ref/'
OUT = '/tmp/claude-0/s/965921153915/scratchpad/models/kei/tmp/'
cal = json.load(open(R + 'cal.json'))
ZS = 1.764 / 1.78        # side image is ~1 % short

def to_px(view, P):
    c = cal[view]; p = c['ppm']
    if view == 'side':  return np.stack([c['cx'] + P[:, 0] * p, c['ground'] - P[:, 2] * ZS * p], -1)
    if view == 'front': return np.stack([c['cx'] - P[:, 1] * p, c['ground'] - P[:, 2] * c['ppm_v']], -1)
    if view == 'rear':  return np.stack([c['cx'] + P[:, 1] * p, c['ground'] - P[:, 2] * c['ppm_v']], -1)

def main(extra=None, tag=''):
    S = surf.Surface()
    G, U, Sg = S.grid(700, 281)
    N = S.normal(U.ravel(), Sg.ravel()).reshape(G.shape)
    for view in ('side', 'front', 'rear'):
        im = Image.open(R + cal[view]['file']).convert('RGB'); d = ImageDraw.Draw(im)
        def line(P, col, w=3):
            q = to_px(view, P); d.line([tuple(a) for a in q], fill=col, width=w)
        for sv, col in ((0, (255, 0, 0)), (S.S_M, (255, 128, 0)), (S.S_H, (200, 200, 0)), (S.S_B, (0, 200, 0)),
                        (S.S_R, (0, 160, 255)), (1.0, (255, 0, 255))):
            j = int(round(sv * 280)); line(G[:, j], col)
        ss = np.linspace(0, 1, 281)
        if view in ('front', 'rear'):
            xs = [1.69, 1.67, 1.62, 1.5, 1.3, 1.1, 0.9, 0.7] if view == 'front' else [-1.69, -1.67, -1.62, -1.5, -1.3]
            for x in xs:
                u = float(surf.u_of_x(x)); P = S(np.full(281, u), ss); line(P, (0, 0, 0), 2)
                line(P * np.array([1, -1, 1]), (0, 0, 0), 2)
        ax = {'side': 1, 'front': 0, 'rear': 0}[view]
        nv = N[..., ax] * (-1 if view == 'rear' else 1)
        sil = (nv[:-1, :-1] > 0) != (nv[1:, 1:] > 0)
        pts = G[:-1, :-1][sil]
        for a in to_px(view, pts): d.point(tuple(a), fill=(0, 255, 255))
        if view in ('front', 'rear'):
            for a in to_px(view, pts * np.array([1, -1, 1])): d.point(tuple(a), fill=(0, 255, 255))
        if extra: extra(view, d, to_px)
        im.thumbnail((1400, 1400)); im.save(OUT + f'ov_{view}{tag}.jpg', quality=85)
    return S

if __name__ == '__main__':
    S = main()
    for x in (1.69, 1.6, 1.25, 0.3, -1.0, -1.6, -1.69):
        u = float(surf.u_of_x(x)); i = int(round(u * (surf.NU - 1)))
        print(x, 'w', round(float(S.w[i]), 3), 'zt', round(float(S.zt[i]), 3), 'zb', round(float(S.zb[i]), 3))
