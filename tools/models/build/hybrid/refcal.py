"""Calibrate reference images: silhouette masks and px<->metre transforms. Writes ref/cal.json"""
import numpy as np, json
from PIL import Image
R='/tmp/claude-0/s/965921153915/scratchpad/models/hybrid/ref/'
def mask_of(name, thr=38):
    a = np.asarray(Image.open(R+name).convert('RGB')).astype(np.float32)
    bg = np.median(np.concatenate([a[:, :12, :], a[:, -12:, :]], axis=1), axis=1, keepdims=True)
    d = np.abs(a - bg).sum(axis=2)
    return a, d > thr
cal = {}
# ---- side (front to the right) ----
a, m = mask_of('side_test.png')
H, W = m.shape
dark = (a.sum(axis=2) < 150)
cols = np.where(m.sum(axis=0) > 6)[0]; x0, x1 = cols.min(), cols.max()
rows_d = np.where(dark[:, x0:x1].sum(axis=1) > 40)[0]; ground = rows_d.max()
ppm = (x1 - x0) / 4.6
rows = np.where(m[:, x0:x1].sum(axis=1) > 6)[0]
print('side: x', x0, x1, 'ppm', ppm, 'ground row', ground, 'top row', rows.min(), 'height', (ground - rows.min()) / ppm)
cal['side'] = dict(file='side_test.png', ppm=ppm, cx=(x0 + x1) / 2, ground=float(ground), flip=1)   # x_car = (px-cx)/ppm ; z = (ground-py)/ppm
prof = []
for xc in np.arange(-2.3, 2.3001, 0.05):
    px = int(round(cal['side']['cx'] + xc * ppm)); px = min(max(px, x0 + 1), x1 - 1)
    col = np.where(m[:ground - 3, px])[0]
    prof.append((round(float(xc), 2), round((ground - col.min()) / ppm, 3), round((ground - col.max()) / ppm, 3)))
print('side top/bottom profile (x, ztop, zbot):'); print(prof)
# ---- top (front to the right) ----
a, m = mask_of('top.png', 30)
cols = np.where(m.sum(axis=0) > 6)[0]; x0, x1 = cols.min(), cols.max()
ppm = (x1 - x0) / 4.6
cxm = (x0 + x1) / 2
# width without mirrors: take rows extent at columns away from mirrors
ys = []
out = []
for xc in np.arange(-2.3, 2.3001, 0.05):
    px = int(round(cxm + xc * ppm)); px = min(max(px, x0 + 1), x1 - 1)
    col = np.where(m[:, px])[0]
    out.append((round(float(xc), 2), int(col.min()), int(col.max())))
mid = np.median([(lo + hi) / 2 for _, lo, hi in out])
print('top: x', x0, x1, 'ppm', ppm, 'centre row', mid)
cal['top'] = dict(file='top.png', ppm=ppm, cx=cxm, cy=float(mid))
print('top half widths (x, upper(left), lower(right)):'); print([(x, round((mid - lo) / ppm, 3), round((hi - mid) / ppm, 3)) for x, lo, hi in out])
# ---- front ----
for nm in ('front', 'rear'):
    a, m = mask_of(nm + '.png', 30)
    H, W = m.shape
    dark = (a.sum(axis=2) < 120)
    rows_d = np.where(dark.sum(axis=1) > 60)[0]; ground = rows_d.max()
    rows = np.where(m.sum(axis=1) > 6)[0]; top = rows.min()
    ppm = (ground - top) / 1.43
    # centre: symmetric -> mean of extents in rows at body (z 0.4..0.8)
    cs = []; wd = []
    for z in np.arange(0.05, 1.44, 0.05):
        py = int(round(ground - z * ppm)); r = np.where(m[py, :])[0]
        cs.append((r.min() + r.max()) / 2); wd.append((round(float(z), 2), round((r.max() - r.min()) / 2 / ppm, 3)))
    cx = float(np.median(cs))
    print(nm, 'ppm', ppm, 'ground', ground, 'top', top, 'cx', cx)
    print(' half widths by z:', wd)
    cal[nm] = dict(file=nm + '.png', ppm=ppm, cx=cx, ground=float(ground))
json.dump(cal, open(R + 'cal.json', 'w'), indent=1)
