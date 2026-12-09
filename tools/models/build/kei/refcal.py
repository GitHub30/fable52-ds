"""Calibrate kei reference images: silhouette masks and px<->metre transforms. Writes ref/cal.json"""
import numpy as np, json
from PIL import Image
R='/tmp/claude-0/s/965921153915/scratchpad/models/kei/ref/'
L, W2, H = 3.395, 1.475, 1.78
def mask_of(name, thr=40):
    a = np.asarray(Image.open(R+name).convert('RGB')).astype(np.float32)
    bg = np.median(np.concatenate([a[:, :12, :], a[:, -12:, :]], axis=1), axis=1, keepdims=True)
    d = np.abs(a - bg).sum(axis=2)
    return a, d > thr
cal = {}
a, m = mask_of('side.png')
Hh, Ww = m.shape
dark = (a.sum(axis=2) < 150)
rowsm = np.where(m.sum(axis=1) > 6)[0]
cols = np.where(m[:int(Hh*0.85)].sum(axis=0) > 6)[0]; x0, x1 = cols.min(), cols.max()
rows_d = np.where(dark[:, x0:x1].sum(axis=1) > 40)[0]; ground = rows_d.max()
ppm = (x1 - x0) / L
print('side: x', x0, x1, 'ppm', ppm, 'ground row', ground, 'top row', rowsm.min(), 'height', (ground - rowsm.min()) / ppm)
cal['side'] = dict(file='side.png', ppm=ppm, cx=(x0 + x1) / 2, ground=float(ground))
prof = []
for xc in np.arange(-1.65, 1.651, 0.05):
    px = int(round(cal['side']['cx'] + xc * ppm))
    col = np.where(m[:ground - 3, px])[0]
    prof.append((round(float(xc), 2), round((ground - col.min()) / ppm, 3), round((ground - col.max()) / ppm, 3)))
print('side (x, ztop):', [(p[0], float(p[1])) for p in prof])
for nm in ('front', 'rear'):
    a, m = mask_of(nm + '.png', 30)
    dark = (a.sum(axis=2) < 120)
    rows_d = np.where(dark.sum(axis=1) > 60)[0]; ground = rows_d.max()
    rows = np.where(m.sum(axis=1) > 6)[0]; top = rows.min()
    ppm = (ground - top) / H
    cs = []; wd = []
    for z in np.arange(0.05, 1.76, 0.05):
        py = int(round(ground - z * ppm)); r = np.where(m[py, :])[0]
        if len(r) == 0: continue
        cs.append((r.min() + r.max()) / 2); wd.append((round(float(z), 2), round((r.max() - r.min()) / 2 / ppm, 3)))
    cx = float(np.median(cs))
    print(nm, 'ppm', ppm, 'ground', ground, 'top', top, 'cx', cx)
    print(' half widths by z:', wd)
    cal[nm] = dict(file=nm + '.png', ppm=ppm, cx=cx, ground=float(ground))
json.dump(cal, open(R + 'cal.json', 'w'), indent=1)
