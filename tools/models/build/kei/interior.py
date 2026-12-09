"""Cabin of the kei (right-hand drive): light greige liner shell with window reveals, floor, upright two-tone dashboard with
tray, dash-mounted shifter, top-mounted centre screen and small meter, separate front seats with armrest, rear bench, door cards."""
import numpy as np, math
import shapely, shapely.geometry as sg, shapely.ops as so
import core, panels, prim, surf
from panels import Part, join, sheet, polys_of
from details import orient, flip, quad, polyplate, wall, skin_at, _n, R_HUMP, Y_HUMP

XF, XRA, RW = surf.X_FA, surf.X_RA, surf.R_WHEEL
YD = -0.33                                   # driver's seat centre (right-hand drive)
EYE = (-0.22, YD, 1.28)                      # assumed driver's eye point (car coordinates)
HUB = np.array([0.42, YD, 1.00]); COL = math.radians(35.0)
AXIS = np.array([-math.cos(COL), 0.0, math.sin(COL)])          # column axis, pointing at the driver
Z_FLOOR, X_FW, X_LUG, Z_LUG, D_UP, D_DOOR = 0.32, 0.95, -1.17, 0.46, 0.030, 0.085
BELT = np.array([(-1.75, 1.15), (-1.40, 1.18), (-1.05, 1.15), (-0.95, 1.125), (1.0, 1.125), (1.10, 1.10), (1.3, 1.08)])


def zbelt(x): return np.interp(x, BELT[:, 0], BELT[:, 1])


def z_low(x):
    x = np.asarray(x, float)
    z = np.where(x > 0.88, 0.95, Z_FLOOR)
    z = np.where(x < X_LUG, Z_LUG, z)
    d = np.abs(x - XRA)
    return np.where(d < 0.40, np.maximum(z, RW + np.sqrt(np.maximum(0.40 ** 2 - d ** 2, 0))), z)


class Side:
    """Half width of the skin as a function of (x, z), from side-view ray casts."""
    def __init__(self, sk):
        self.xs = np.arange(-1.72, 1.721, 0.02); self.zs = np.arange(0.18, 1.78, 0.01)
        X, Z = np.meshgrid(self.xs, self.zs, indexing='ij')
        us = sk.lift('S', np.stack([X.ravel(), Z.ravel()], -1), iters=3)
        y = np.full(len(us), np.nan); ok = ~np.isnan(us[:, 0])
        y[ok] = sk.P(us[ok])[:, 1]
        self.Y = y.reshape(X.shape)

    def __call__(self, x, z):
        i = np.clip(np.rint((np.asarray(x) - self.xs[0]) / 0.02).astype(int), 0, len(self.xs) - 1)
        j = np.clip(np.rint((np.asarray(z) - self.zs[0]) / 0.01).astype(int), 0, len(self.zs) - 1)
        return self.Y[i, j]

    def clamp(self, p, margin=0.02):
        yl = self(p.P[:, 0], p.P[:, 2]) - margin
        ok = ~np.isnan(yl)
        over = ok & (np.abs(p.P[:, 1]) > yl)
        p.P[over, 1] = np.sign(p.P[over, 1]) * np.maximum(yl[over], 0.0)
        return p


def liner(sk, faces):
    """Inner shell (left half): offset skin with window holes, facing the cabin, plus window reveals."""
    S = sk.S
    us_ = np.linspace(0.0, float(surf.u_of_x(1.17)), 420); ss = np.linspace(0, 1, 500)
    lo = []; bl = []
    for u in us_:
        P = S(np.full_like(ss, u), ss)
        side = ss < 0.80
        x = float(surf.x_of_u(u))
        def cross(zv):
            k = np.where(side & (P[:, 2] >= zv))[0]
            return ss[k[0]] if len(k) else None
        s0 = cross(float(z_low(x))); s1 = cross(float(zbelt(x)) - 0.012)
        s0 = 0.0 if s0 is None else s0
        s1 = max(s0, s1 if s1 is not None else s0)
        lo.append((sk.a_of_u(u), sk.v_of_s(s0))); bl.append((sk.a_of_u(u), sk.v_of_s(s1)))
    lo = np.array(lo); bl = np.array(bl)
    a1 = lo[-1, 0]
    full = sg.Polygon(np.vstack([lo, [(a1, sk.V1), (0.0, sk.V1)]])).buffer(0)
    upper = sg.Polygon(np.vstack([bl, [(a1, sk.V1), (0.0, sk.V1)]])).buffer(0)
    lower = full.difference(upper).buffer(-1e-5)
    holes = [faces[n].buffer(-0.018, join_style=1) for n in ('fq_glass', 'fd_glass', 'rd_glass', 'rq_glass')]
    holes += [faces['ws'].buffer(-0.040, join_style=1), faces['rglass'].buffer(-0.030, join_style=1)]
    hu = so.unary_union(holes)
    upper = upper.intersection(full).difference(hu.buffer(0.0008))

    def depth(P, av):
        zb = zbelt(P[:, 0])
        t = np.clip((zb - 0.012 - P[:, 2]) / 0.10, 0, 1)
        d = D_UP + (D_DOOR - D_UP) * (t * t * (3 - 2 * t))
        d = np.where(P[:, 0] < -1.50, np.minimum(d, 0.06 - 0.03 * np.clip((-1.50 - P[:, 0]) / 0.12, 0, 1)), d)
        d = np.where(P[:, 0] > X_FW + 0.02, np.minimum(d, D_UP), d)
        return d
    parts = []
    for poly, mat, nm in ((upper, 'int_light', 'liner_up'), (lower, 'int_beige', 'liner_low')):
        s = sheet(sk, poly, nm, depth=depth, h=0.085, hb=0.035, mat=mat, refine=1)
        if s is not None: parts.append(flip(s))
    for k, hpoly in enumerate(holes):
        w = wall(sk, hpoly, 0.004, D_UP + 0.002, f'reveal{k}', 'int_light', inward=True, hb=0.035)
        if w is not None: parts.append(w)
    return parts


def plate(poly, zfun, name, mat, up=True, h=0.25):
    """Horizontal sheet over a 2D polygon (x, y) at height zfun(x, y)."""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    poly = sg.polygon.orient(poly, 1.0)
    ring = np.asarray(poly.exterior.segmentize(h).coords)[:-1]
    g = core.hexgrid(poly.bounds, h); ins = poly.buffer(-0.4 * h)
    g = g[shapely.contains_xy(ins, g[:, 0], g[:, 1])] if (len(g) and not ins.is_empty) else np.zeros((0, 2))
    pts = np.vstack([ring, g]); n = len(ring)
    vo, eo, fo, ov, oe, of = delaunay_2d_cdt([Vector((float(p[0]), float(p[1]))) for p in pts], [(i, (i + 1) % n) for i in range(n)], [], 0, 1e-7)
    V = np.array([(v.x, v.y) for v in vo]); Fc = np.array([f for f in fo if len(f) == 3], int)
    cen = V[Fc].mean(1); Fc = Fc[shapely.contains_xy(poly, cen[:, 0], cen[:, 1])]
    P = np.column_stack([V, zfun(V[:, 0], V[:, 1])])
    p = Part(name, P, np.zeros_like(P), Fc, V.copy(), mat, 'Details')
    p.N = prim.smooth_normals(p.P, p.F)
    return orient(p, d=(0, 0, 1.0 if up else -1.0))


def vplate(x, y0, y1, z0, z1, name, mat, face=-1, ny=8, nz=3):
    """Vertical plate at constant x facing -x (face=-1) or +x."""
    p = quad((x, (y0 + y1) / 2, (z0 + z1) / 2), (0, 1, 0), (0, 0, 1), y1 - y0, z1 - z0, name, mat, nu=ny, nv=nz)
    return orient(p, d=(face, 0, 0))


def steering():
    """Steering wheel in steer coordinates (x left, y along the column towards the driver, z up in the wheel plane)."""
    parts = []
    n, m = 36, 10
    ph = np.linspace(0, 2 * math.pi, n, endpoint=False)
    R0 = 0.178
    cx_ = np.sign(np.cos(ph)) * np.abs(np.cos(ph)) ** 0.86; sz_ = np.sign(np.sin(ph)) * np.abs(np.sin(ph)) ** 0.86
    ctr = np.stack([R0 * cx_, np.zeros(n), R0 * 0.985 * sz_ - 0.002], -1)
    tg = _n(np.roll(ctr, -1, 0) - np.roll(ctr, 1, 0)); ax = np.array([0, 1.0, 0]); rad = _n(np.cross(tg, ax))
    th = np.linspace(0, 2 * math.pi, m, endpoint=False)
    rt = 0.0155
    P = ctr[:, None, :] + rt * (np.cos(th)[None, :, None] * rad[:, None, :] + np.sin(th)[None, :, None] * ax[None, None, :])
    N = np.cos(th)[None, :, None] * rad[:, None, :] + np.sin(th)[None, :, None] * ax[None, None, :]
    Fc = prim.grid_faces(n, m, wrap_u=True, wrap_v=True)
    P = P.reshape(-1, 3); N = np.broadcast_to(N, (n, m, 3)).reshape(-1, 3).copy()
    fn = np.cross(P[Fc[:, 1]] - P[Fc[:, 0]], P[Fc[:, 2]] - P[Fc[:, 0]])
    if ((fn * N[Fc[:, 0]]).sum(1) < 0).mean() > 0.5: Fc = Fc[:, ::-1]
    parts.append(Part('sw_rim', P, N, Fc, None, 'int_dark', 'Steering'))
    parts.append(prim.rbox((0, -0.030, -0.004), (0.150, 0.050, 0.112), 0.022, 'sw_pad', 'int_mid', 'Steering', n=3))
    for sgn in (-1, 1):
        parts.append(prim.xform(prim.rbox((0, 0, 0), (0.115, 0.020, 0.050), 0.009, 'sw_spoke', 'int_piano', 'Steering', n=2), R=prim.rot('y', sgn * 6), t=(sgn * 0.118, -0.016, -0.010)))
        parts.append(prim.rbox((sgn * 0.112, -0.0055, -0.008), (0.060, 0.004, 0.030), 0.0015, 'sw_btn', 'int_mid', 'Steering', n=1))
    parts.append(prim.rbox((0, -0.018, -0.112), (0.046, 0.018, 0.105), 0.008, 'sw_spoke', 'int_piano', 'Steering', n=2))
    parts.append(orient(prim.lathe(np.array([(0.040, -0.085), (0.046, -0.050), (0.060, -0.040)]), 16, 'y', name='sw_boss', mat='int_dark', group='Steering'), away=(0, -0.06, 0)))
    return parts


def dashboard(sk, side):
    """Upright two-tone dashboard lofted across the car: dark top pad, light face with a full-width tray shelf, knee panel, toe board."""
    ys = np.concatenate([np.linspace(-0.70, -0.60, 3), np.linspace(-0.54, 0.54, 19), np.linspace(0.60, 0.70, 3)])
    wsx = lambda y: np.interp(abs(y), [0, 0.4, 0.6, 0.68, 0.72], [1.162, 1.162, 1.158, 1.148, 1.13])
    top = []; face = []
    for y in ys:
        x1 = wsx(y) - 0.015
        P, N = skin_at(sk, 'T', x1, min(abs(y), 0.66))
        z1 = min(P[2] - 0.032, 1.115)
        tp = [(x1 + 0.03, z1 - 0.02), (x1, z1), (x1 - 0.10, min(z1, 1.104)), (0.90, 1.098), (0.82, 1.094), (0.788, 1.086), (0.774, 1.068)]
        fc = [(0.774, 1.068), (0.772, 1.02), (0.774, 0.955), (0.760, 0.946), (0.712, 0.942), (0.704, 0.934), (0.712, 0.926), (0.765, 0.922),
              (0.772, 0.90), (0.770, 0.80), (0.758, 0.72), (0.768, 0.64), (0.80, 0.58), (0.86, 0.52), (X_FW - 0.01, 0.46), (X_FW, Z_FLOOR - 0.01)]
        top.append([(a, y, b) for a, b in tp]); face.append([(a, y, b) for a, b in fc])
    out = []
    for secs, mat, nm in ((top, 'int_dark', 'dash_top'), (face, 'int_beige', 'dash_face')):
        p = prim.loft(np.array(secs), nm, mat, 'Details', closed=False, caps=False, angle=50)
        orient(p, d=(-0.7, 0, 0.7))
        side.clamp(p, 0.020)
        out.append(p)
    return out


def slab(c, n, w, h, t, mat_face, name, mat_body='int_piano'):
    n = _n(np.asarray(n, float)); ev = _n(np.array([0, 0, 1.0]) - n * n[2]); eu = np.cross(ev, n)
    Rm = np.stack([eu, ev, n], 1)
    out = [prim.xform(prim.rbox((0, 0, 0), (w + 0.014, h + 0.014, t), 0.006, name + '_body', mat_body, n=2), R=Rm, t=np.asarray(c) - n * (t / 2 + 0.0005))]
    out.append(quad(c, eu, ev, w, h, name, mat_face))
    return out


def round_vent(c, r, name='vent'):
    """Round air vent on the dash face (facing -x)."""
    prof = np.array([(r + 0.008, 0.004), (r + 0.006, -0.003), (r, -0.004), (r - 0.002, 0.012), (0.0, 0.014)])
    p = prim.lathe(prof, 24, 'x', name=name, mat='int_piano', angle=50)
    p.P[:, 0] = -p.P[:, 0]; p.F = p.F[:, ::-1]; p.N[:, 0] = -p.N[:, 0]
    p.P += np.asarray(c, float)
    orient(p, d=(-1, 0, 0))
    out = [p]
    for k in range(4):
        z = c[2] + (k - 1.5) * r * 0.45
        out.append(prim.rbox((c[0] + 0.006, c[1], z), (0.004, 2 * math.sqrt(max(r * r - (z - c[2]) ** 2, 1e-6)) * 0.95, 0.004), 0.001, name + '_vane', 'int_dark', n=1))
    return out


def seat(cx, cy, zc, w=0.50, name='seat', H=0.60, a=22, L=0.50, head=True):
    """Upholstered seat: centre insert, bolsters, backrest, headrest.  cx, zc = rear edge of the cushion top."""
    parts = []
    parts.append(prim.xform(prim.rbox((0, 0, 0), (L, w - 0.10, 0.12), 0.045, name, 'int_fabric2', n=3), R=prim.rot('y', -5), t=(cx + L / 2 - 0.01, cy, zc - 0.05)))
    for sgn in (-1, 1):
        parts.append(prim.xform(prim.rbox((0, 0, 0), (L - 0.02, 0.075, 0.14), 0.035, name, 'int_fabric', n=3), R=prim.rot('y', -5), t=(cx + L / 2, cy + sgn * (w / 2 - 0.035), zc - 0.032)))
    parts.append(prim.xform(prim.rbox((0, 0, 0), (L + 0.01, w, 0.05), 0.02, name, 'int_fabric', n=2), R=prim.rot('y', -5), t=(cx + L / 2, cy, zc - 0.12)))
    Rb = prim.rot('y', -a)
    up = Rb @ np.array([0, 0, 1.0])
    base = np.array([cx + 0.03, cy, zc - 0.02])
    parts.append(prim.xform(prim.rbox((0, 0, 0), (0.10, w - 0.12, H), 0.045, name, 'int_fabric2', n=3), R=Rb, t=base + up * (H / 2)))
    parts.append(prim.xform(prim.rbox((0, 0, 0), (0.10, w, H + 0.02), 0.04, name, 'int_fabric', n=3), R=Rb, t=base + up * (H / 2) + Rb @ np.array([-0.035, 0, 0])))
    for sgn in (-1, 1):
        parts.append(prim.xform(prim.rbox((0, 0, 0), (0.12, 0.075, H - 0.06), 0.035, name, 'int_fabric', n=3), R=Rb, t=base + up * (H / 2 - 0.02) + [0.012, sgn * (w / 2 - 0.04), 0]))
    if head:
        hc = base + up * (H + 0.10) + [0.0, 0, 0]
        parts.append(prim.xform(prim.rbox((0, 0, 0), (0.10, 0.26, 0.17), 0.045, name, 'int_fabric', n=3), R=Rb, t=hc))
        for sgn in (-1, 1):
            parts.append(prim.tube(np.array([base + up * (H - 0.02) + [0, sgn * 0.06, 0], hc + [0, sgn * 0.06, 0]]), 0.006, 6, name, 'chrome', caps=False))
    return parts


def rear_bench(side):
    parts = []
    cx, zc, L, H = -1.12, 0.64, 0.50, 0.64
    for cy in (-0.245, 0.245):
        parts += seat(cx, cy, zc, w=0.48, name='bench', H=H, a=24, L=L, head=False)
        Rb = prim.rot('y', -24); up = Rb @ np.array([0, 0, 1.0])
        hc = np.array([cx + 0.03, cy, zc - 0.02]) + up * (H + 0.08)
        parts.append(prim.xform(prim.rbox((0, 0, 0), (0.09, 0.24, 0.14), 0.04, 'bench_head', 'int_fabric', n=3), R=Rb, t=hc))
    parts.append(prim.rbox((cx + L / 2, 0, (zc - 0.14 + Z_FLOOR) / 2), (L - 0.04, 0.96, zc - 0.14 - Z_FLOOR + 0.02), 0.02, 'bench_base', 'int_dark', n=1))
    return parts


def build(sk, faces):
    side = Side(sk)
    L = []; W = []
    L += liner(sk, faces)
    # ---------------- floors
    def rect(x0, x1, y0, y1): return sg.box(x0, y0, x1, y1)
    fl = plate(rect(-1.10, X_FW, -0.70, 0.70), lambda x, y: np.full_like(x, Z_FLOOR), 'floor', 'int_carpet')
    W.append(side.clamp(fl, 0.03))
    lg = plate(rect(-1.64, -1.10, -0.70, 0.70), lambda x, y: np.full_like(x, Z_LUG), 'floor_lug', 'int_carpet')
    W.append(side.clamp(lg, 0.03))
    W.append(side.clamp(vplate(-1.10, -0.70, 0.70, Z_FLOOR, Z_LUG, 'floor_step', 'int_carpet', face=+1, ny=6, nz=1), 0.03))
    # ---------------- dashboard and what stands on it
    W += dashboard(sk, side)
    # meter: small display on the dash top behind the wheel, with a low hood
    mc = np.array([0.86, YD, 1.128])
    nm = _n(np.array(EYE) - mc)
    W += slab(mc, nm, 0.170, 0.052, 0.020, 'screen_meter', 'meter')
    hood = np.array([[(mc[0] + 0.10, YD + s * 0.112, 1.095), (mc[0] + 0.07, YD + s * 0.112, 1.150), (mc[0] - 0.012, YD + s * 0.105, 1.165), (mc[0] - 0.026, YD + s * 0.105, 1.158)] for s in (-1, -0.5, 0, 0.5, 1)])
    hp = prim.loft(hood, 'meter_hood', 'int_dark', 'Details', closed=False, caps=False, angle=40)
    W.append(orient(hp, d=(0, 0, 1.0)))
    for sgn in (-1, 1):
        sp = np.array([(mc[0] + 0.10, YD + sgn * 0.112, 1.095), (mc[0] + 0.07, YD + sgn * 0.112, 1.150), (mc[0] - 0.012, YD + sgn * 0.105, 1.165), (mc[0] - 0.02, YD + sgn * 0.105, 1.094)])
        W.append(orient(polyplate(sp[:, [0, 2]] - sp[0, [0, 2]], (sp[0] * [1, 0, 1] + [0, YD + sgn * 0.108, 0], np.array([1.0, 0, 0]), np.array([0, 0, 1.0])), 'meter_hood', 'int_dark'), d=(0, sgn, 0)))
    # centre screen standing on the dash top
    sc = np.array([0.835, 0.03, 1.168])
    W += slab(sc, (-0.97, 0.0, 0.22), 0.205, 0.120, 0.022, 'screen_center', 'cscreen')
    W.append(prim.rbox((0.855, 0.03, 1.10), (0.05, 0.10, 0.04), 0.01, 'cscreen_foot', 'int_piano', n=1))
    # vents, vent band under the shelf, switches, shifter, glovebox
    W += round_vent((0.772, -0.585, 1.005), 0.040) + round_vent((0.772, 0.585, 1.005), 0.040) + round_vent((0.772, -0.085, 1.005), 0.038)
    W.append(prim.rbox((0.774, 0.13, 0.900), (0.012, 0.40, 0.030), 0.005, 'vent_band', 'black_gloss', n=1))
    for k in range(9):
        W.append(prim.rbox((0.768, -0.05 + 0.045 * k, 0.900), (0.006, 0.004, 0.026), 0.001, 'vent_fin', 'int_dark', n=1))
    W.append(prim.rbox((0.772, 0.05, 0.855), (0.012, 0.20, 0.036), 0.006, 'climate', 'int_piano', n=1))
    W.append(prim.rbox((0.766, -0.075, 0.838), (0.012, 0.075, 0.135), 0.010, 'shift_gate', 'int_piano', n=1))
    W.append(prim.tube(np.array([(0.765, -0.075, 0.875), (0.735, -0.075, 0.882), (0.700, -0.075, 0.892)]), 0.007, 8, 'shift_lever', 'silver', caps=True))
    W.append(prim.rbox((0.690, -0.075, 0.898), (0.045, 0.034, 0.055), 0.014, 'shift_knob', 'int_piano', n=2))
    W.append(prim.rbox((0.760, 0.38, 0.72), (0.014, 0.40, 0.004), 0.001, 'glovebox_line', 'int_mid', n=1))
    W.append(prim.rbox((0.760, 0.38, 0.775), (0.014, 0.06, 0.016), 0.004, 'glovebox_latch', 'int_mid', n=1))
    W.append(prim.rbox((0.762, -0.50, 0.72), (0.012, 0.16, 0.06), 0.01, 'switch_panel', 'int_piano', n=1))
    # ---------------- steering column, stalks, pedals
    colp = np.array([HUB - AXIS * 0.02, HUB - AXIS * 0.44])
    W.append(prim.tube(colp, 0.05, 14, 'column', 'int_dark', caps=True, radii=[0.048, 0.062]))
    lat = np.array([0, 1.0, 0])
    for sgn in (-1, 1):
        b = HUB - AXIS * 0.085
        W.append(prim.tube(np.array([b + lat * sgn * 0.04, b + lat * sgn * 0.12 + AXIS * 0.01, b + lat * sgn * 0.155 + AXIS * 0.012]), 0.008, 8, 'stalk', 'int_piano', caps=True))
    for y, w, h, zc in ((YD + 0.07, 0.07, 0.055, 0.45), (YD - 0.09, 0.045, 0.11, 0.43)):
        W.append(prim.xform(prim.rbox((0, 0, 0), (0.012, w, h), 0.004, 'pedal', 'black_plastic', n=1), R=prim.rot('y', 25), t=(0.80, y, zc)))
        W.append(prim.tube(np.array([(0.805, y, zc), (0.86, y, zc + 0.16)]), 0.008, 6, 'pedal_arm', 'black_plastic', caps=False))
    # ---------------- seats
    W += seat(-0.30, YD, 0.60, name='seat_d'); W += seat(-0.30, -YD, 0.60, name='seat_p')
    W.append(prim.xform(prim.rbox((0, 0, 0), (0.36, 0.10, 0.09), 0.035, 'armrest', 'int_fabric', n=3), t=(-0.10, YD + 0.30, 0.82)))
    for cy in (YD, -YD):
        W.append(prim.rbox((-0.05, cy, (0.48 + Z_FLOOR) / 2), (0.44, 0.40, 0.48 - Z_FLOOR), 0.02, 'seat_base', 'int_dark', n=1))
    W += rear_bench(side)
    # ---------------- door cards (left; mirrored): armrest, pocket, pull handle, fabric insert, inner handle
    for x0, x1, nm_ in ((0.06, 0.74, 'fd'), (-0.92, -0.20, 'sd')):
        yy = float(np.nan_to_num(side((x0 + x1) / 2, 0.80), nan=0.66)) - D_DOOR
        L.append(prim.rbox(((x0 + x1) / 2, yy - 0.022, 0.745), (x1 - x0 - 0.04, 0.07, 0.045), 0.018, 'door_arm', 'int_dark', n=2))
        L.append(prim.rbox(((x0 + x1) / 2 + 0.02, yy - 0.004, 0.93), (x1 - x0 - 0.16, 0.02, 0.20), 0.03, 'door_insert', 'int_fabric', n=2))
        hx = x1 - 0.12 if nm_ == 'fd' else x0 + 0.12
        L.append(prim.rbox((hx, yy - 0.002, 1.04), (0.11, 0.018, 0.05), 0.012, 'door_handle_pocket', 'int_dark', n=1))
        L.append(prim.rbox((hx, yy - 0.009, 1.04), (0.07, 0.012, 0.014), 0.005, 'door_handle', 'silver', n=1))
        L.append(prim.rbox(((x0 + x1) / 2, yy - 0.012, 0.52), (x1 - x0 - 0.10, 0.04, 0.10), 0.015, 'door_pocket', 'int_dark', n=1))
    # ---------------- overhead: sun visors, grab handles, map lamp, interior mirror
    for cy in (-0.34, 0.34):
        Pv, Nv = skin_at(sk, 'T', 0.62, abs(cy))
        W.append(prim.xform(prim.rbox((0, 0, 0), (0.16, 0.36, 0.022), 0.01, 'visor', 'int_light', n=2), R=prim.rot('y', 12), t=(0.58, cy, Pv[2] - D_UP - 0.03)))
    for x in (0.20, -0.62):
        yy = float(np.nan_to_num(side(x, 1.60), nan=0.62)) - D_UP - 0.04
        L.append(prim.xform(prim.rbox((0, 0, 0), (0.22, 0.026, 0.045), 0.012, 'grab', 'int_light', n=2), R=prim.rot('x', 40), t=(x, yy, 1.62)))
    Pm, Nm = skin_at(sk, 'T', 0.50, 0.0)
    W.append(prim.rbox((0.50, 0.0, Pm[2] - D_UP - 0.015), (0.16, 0.20, 0.03), 0.012, 'map_lamp', 'int_light', n=2))
    mc_ = np.array([0.60, 0.0, 1.565])
    n_ = _n(_n(np.array(EYE) - mc_) + np.array([-1.0, 0, 0]))
    ev = _n(np.array([0, 0, 1.0]) - n_ * n_[2]); eu = np.cross(ev, n_)
    W.append(prim.xform(prim.rbox((0, 0, 0), (0.215, 0.062, 0.028), 0.012, 'imirror_body', 'black_plastic', n=2), R=np.stack([eu, ev, n_], 1), t=mc_ - n_ * 0.0145))
    W.append(quad(mc_, eu, ev, 0.196, 0.045, 'imirror_glass', 'mirror'))
    Pg, Ng = skin_at(sk, 'T', 0.70, 0.0)
    W.append(prim.tube(np.array([mc_ - n_ * 0.02, Pg - Ng * 0.006]), 0.011, 8, 'imirror_stem', 'black_plastic', caps=False))
    st = steering()
    return L, W, st, dict(hub=tuple(HUB), axis=tuple(AXIS))
