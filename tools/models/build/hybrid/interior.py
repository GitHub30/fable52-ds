"""Cabin (right-hand drive): liner shell with window reveals, floor, dashboard, displays, console, seats, steering wheel."""
import numpy as np, math
import shapely, shapely.geometry as sg, shapely.ops as so
import core, panels, prim, surf
from panels import Part, join, sheet, polys_of
from details import orient, flip, quad, polyplate, wall, skin_at, _n, R_HUMP, Y_HUMP

XF, XRA, RW = surf.X_FA, surf.X_RA, surf.R_WHEEL
YD = -0.37                                   # driver's seat centre (right-hand drive)
EYE = (0.02, YD, 1.15)                       # assumed driver's eye point (car coordinates)
HUB = np.array([0.555, YD, 0.905]); COL = math.radians(24.0)
AXIS = np.array([-math.cos(COL), 0.0, math.sin(COL)])          # column axis, pointing at the driver
Z_FLOOR, X_FW, X_BH, Z_COVER, D_UP, D_DOOR = 0.265, 0.885, -1.30, 0.97, 0.035, 0.11
BELT = np.array([(-2.3, 1.06), (-1.9, 1.10), (-1.515, 1.127), (-1.36, 1.09), (-1.15, 1.058), (-1.01, 1.035), (-0.78, 1.012), (-0.52, 0.998),
                 (-0.1, 0.988), (0.5, 0.988), (0.99, 1.0), (1.4, 0.97)])


def zbelt(x): return np.interp(x, BELT[:, 0], BELT[:, 1])


def z_low(x):
    x = np.asarray(x, float)
    z = np.where(x > X_FW, 0.93, 0.262)
    d = np.abs(x - XRA)
    z = np.where(d < 0.42, np.maximum(z, RW + np.sqrt(np.maximum(0.42 ** 2 - d ** 2, 0))), z)
    return np.where(x < X_BH, 0.93, z)


class Side:
    """Half width of the skin as a function of (x, z), from side-view ray casts."""
    def __init__(self, sk):
        self.xs = np.arange(-2.30, 2.301, 0.02); self.zs = np.arange(0.18, 1.46, 0.01)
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
    us_ = np.linspace(0.0, float(surf.u_of_x(1.335)), 420); ss = np.linspace(0, 1, 500)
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
    holes = [faces[n].buffer(-0.020, join_style=1) for n in ('sail', 'fd_glass', 'rd_glass', 'rq_glass')]
    holes += [faces['ws'].buffer(-0.038, join_style=1), faces['rear_glass'].buffer(-0.040, join_style=1)]
    hu = so.unary_union(holes)
    upper = upper.intersection(full).difference(hu.buffer(0.0008))

    def depth(P, av):
        zb = zbelt(P[:, 0])
        t = np.clip((zb - 0.012 - P[:, 2]) / 0.10, 0, 1)
        d = D_UP + (D_DOOR - D_UP) * (t * t * (3 - 2 * t))
        d = np.where(P[:, 0] < -1.95, np.minimum(d, 0.035 - 0.02 * np.clip((-1.95 - P[:, 0]) / 0.2, 0, 1)), d)
        d = np.where(P[:, 0] > X_FW + 0.02, np.minimum(d, D_UP), d)
        return d
    parts = []
    for poly, mat, nm in ((upper, 'int_light', 'liner_up'), (lower, 'int_dark', 'liner_low')):
        s = sheet(sk, poly, nm, depth=depth, h=0.085, hb=0.035, mat=mat, refine=1)
        if s is not None: parts.append(flip(s))
    for k, hpoly in enumerate(holes):
        w = wall(sk, hpoly, 0.004, D_UP + 0.002, f'reveal{k}', 'int_dark', inward=True, hb=0.035)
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


def dashboard(sk, side):
    """Dashboard lofted across the car: top pad from the windscreen base to the brow, face, knee panel, toe."""
    ys = np.concatenate([np.linspace(-0.80, -0.62, 4), np.linspace(-0.56, 0.56, 15), np.linspace(0.62, 0.80, 4)])
    wsx = lambda y: np.interp(abs(y), [0, 0.25, 0.5, 0.64, 0.70, 0.80], [1.345, 1.335, 1.30, 1.268, 1.22, 1.15])
    secs = []
    for y in ys:
        x1 = wsx(y) - 0.012
        P, N = skin_at(sk, 'T', x1, min(abs(y), 0.66))
        z1 = P[2] - 0.045
        bx = 0.80 + 0.03 * (abs(y) / 0.8) ** 2        # brow sweeps forward towards the doors
        prof = [(x1 + 0.04, z1 - 0.012), (x1, z1), (x1 - 0.12, z1 + 0.012), (bx + 0.22, 1.000), (bx + 0.08, 1.004), (bx + 0.02, 1.000), (bx - 0.012, 0.988),
                (bx - 0.015, 0.968), (bx - 0.006, 0.935), (bx + 0.004, 0.86), (bx + 0.02, 0.76), (bx + 0.045, 0.66), (X_FW - 0.01, 0.52), (X_FW, 0.42), (X_FW, Z_FLOOR - 0.01)]
        secs.append([(a, y, b) for a, b in prof])
    p = prim.loft(np.array(secs), 'dash', 'int_dark', 'Details', closed=False, caps=False, angle=50)
    orient(p, d=(-0.6, 0, 0.8))
    side.clamp(p, 0.022)
    return p


def seat(cx, cy, zc, w=0.50, rear=False, name='seat'):
    """Simple upholstered seat from rounded boxes: cushion, bolsters, backrest, headrest.  cx, zc = rear edge of the cushion top."""
    parts = []
    ry = prim.rot('y', 0)
    L = 0.50
    parts.append(prim.xform(prim.rbox((0, 0, 0), (L, w - 0.10, 0.13), 0.045, name, 'int_fabric', n=3), R=prim.rot('y', -5), t=(cx + L / 2 - 0.01, cy, zc - 0.045)))
    for sgn in (-1, 1):
        parts.append(prim.xform(prim.rbox((0, 0, 0), (L - 0.03, 0.085, 0.14), 0.04, name, 'int_dark', n=3), R=prim.rot('y', -5), t=(cx + L / 2, cy + sgn * (w / 2 - 0.04), zc - 0.03)))
    a = 22 if not rear else 25
    H = 0.60
    Rb = prim.rot('y', -a)                                   # tilt back
    up = Rb @ np.array([0, 0, 1.0])
    base = np.array([cx + 0.03, cy, zc - 0.02])
    parts.append(prim.xform(prim.rbox((0, 0, 0), (0.11, w - 0.12, H), 0.045, name, 'int_fabric', n=3), R=Rb, t=base + up * (H / 2)))
    for sgn in (-1, 1):
        parts.append(prim.xform(prim.rbox((0, 0, 0), (0.13, 0.085, H - 0.06), 0.04, name, 'int_dark', n=3), R=Rb, t=base + up * (H / 2 - 0.02) + [0.012, sgn * (w / 2 - 0.045), 0]))
    hc = base + up * (H + 0.09) + [0.012, 0, 0]
    parts.append(prim.xform(prim.rbox((0, 0, 0), (0.10, 0.25, 0.17), 0.045, name, 'int_fabric', n=3), R=Rb, t=hc))
    for sgn in (-1, 1):
        parts.append(prim.tube(np.array([base + up * (H - 0.02) + [0, sgn * 0.06, 0], hc + [0, sgn * 0.06, 0]]), 0.006, 6, name, 'chrome', caps=False))
    parts.append(prim.rbox((cx + L / 2, cy, (zc - 0.10 + Z_FLOOR) / 2), (L - 0.06, w - 0.14, zc - 0.10 - Z_FLOOR + 0.02), 0.02, name + '_base', 'int_dark', n=1))
    return parts


def rear_bench(side):
    parts = []
    cx, zc = -0.98, 0.475
    L = 0.50
    parts.append(prim.xform(prim.rbox((0, 0, 0), (L, 1.26, 0.14), 0.05, 'bench', 'int_fabric', n=3), R=prim.rot('y', -6), t=(cx + L / 2, 0, zc - 0.05)))
    parts.append(prim.rbox((cx + L / 2 + 0.01, 0, (zc - 0.10 + Z_FLOOR) / 2), (L - 0.02, 1.30, zc - 0.10 - Z_FLOOR + 0.02), 0.02, 'bench_base', 'int_dark', n=1))
    Rb = prim.rot('y', -25); up = Rb @ np.array([0, 0, 1.0]); H = 0.62
    base = np.array([cx + 0.05, 0, zc - 0.03])
    parts.append(prim.xform(prim.rbox((0, 0, 0), (0.12, 0.99, H), 0.05, 'bench_back', 'int_fabric', n=3), R=Rb, t=base + up * (H / 2)))
    for sgn in (-1, 1):
        parts.append(prim.xform(prim.rbox((0, 0, 0), (0.12, 0.16, 0.27), 0.045, 'bench_wing', 'int_fabric', n=3), R=Rb, t=base + up * (H - 0.135) + [0, sgn * 0.565, 0]))
    for y in (-0.38, 0.0, 0.38):
        hc = base + up * (H + 0.07) + [0.01, y, 0]
        parts.append(prim.xform(prim.rbox((0, 0, 0), (0.09, 0.22 if y else 0.18, 0.14 if y else 0.10), 0.04, 'bench_head', 'int_fabric', n=3), R=Rb, t=hc))
    return parts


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


def build(sk, faces):
    side = Side(sk)
    L = []; W = []
    L += liner(sk, faces)
    # ---------------- floor, firewall, bulkhead, luggage cover
    def rect(x0, x1, y0, y1): return sg.box(x0, y0, x1, y1)
    fl = plate(rect(-1.00, X_FW, -0.84, 0.84), lambda x, y: np.full_like(x, Z_FLOOR), 'floor', 'int_carpet')
    W.append(side.clamp(fl, 0.03))
    W.append(plate(rect(X_BH, -1.00, -Y_HUMP - 0.01, Y_HUMP + 0.01), lambda x, y: np.full_like(x, Z_FLOOR), 'floor_r', 'int_carpet'))
    W.append(vplate(X_BH, -Y_HUMP - 0.01, Y_HUMP + 0.01, Z_FLOOR, Z_COVER, 'bulkhead', 'int_carpet', face=+1, ny=4, nz=4))
    for sgn in (-1, 1):
        b = vplate(X_BH, sgn * Y_HUMP if sgn > 0 else -0.84, 0.84 if sgn > 0 else -Y_HUMP, 0.73, Z_COVER, 'bulkhead', 'int_carpet', face=+1, ny=4, nz=2)
        W.append(side.clamp(b, 0.03))
    xs = np.linspace(-2.285, X_BH + 0.10, 28)
    yc = np.nan_to_num(side(xs, np.full_like(xs, Z_COVER)), nan=0.05) - 0.022
    yc = np.maximum(yc, 0.03)
    cov = sg.Polygon(np.vstack([np.stack([xs, yc], -1), np.stack([xs, -yc], -1)[::-1]])).buffer(0)
    W.append(plate(cov, lambda x, y: np.full_like(x, Z_COVER), 'cover', 'int_carpet', h=0.2))
    # ---------------- dashboard and what stands on it
    W.append(dashboard(sk, side))
    nm = _n(np.array([-math.cos(math.radians(20)), 0, math.sin(math.radians(20))]))
    def slab(c, n, w, h, t, mat_face, name, mat_body='int_piano'):
        n = _n(np.asarray(n, float)); ev = _n(np.array([0, 0, 1.0]) - n * n[2]); eu = np.cross(ev, n)
        Rm = np.stack([eu, ev, n], 1)
        out = [prim.xform(prim.rbox((0, 0, 0), (w + 0.014, h + 0.014, t), 0.006, name + '_body', mat_body, n=2), R=Rm, t=np.asarray(c) - n * (t / 2 + 0.0005))]
        out.append(quad(c, eu, ev, w, h, name, mat_face))
        return out
    mc = np.array([0.905, YD, 1.052])
    W += slab(mc, nm, 0.186, 0.058, 0.022, 'screen_meter', 'meter')
    hood = np.array([[(mc[0] + 0.030, YD + s * 0.112, 1.090), (mc[0] + 0.18, YD + s * 0.125, 1.02), (mc[0] + 0.18, YD + s * 0.125, 0.99), (mc[0] + 0.012, YD + s * 0.112, 0.995)] for s in (-1, -0.5, 0, 0.5, 1)])
    hp = prim.loft(hood, 'meter_hood', 'int_dark', 'Details', closed=True, caps=True, angle=40)
    W.append(hp)
    sc = np.array([0.772, 0.0, 1.012])
    W += slab(sc, (-0.965, -0.10, 0.24), 0.292, 0.118, 0.016, 'screen_center', 'cscreen')
    W.append(prim.rbox((0.80, 0.0, 0.945), (0.05, 0.10, 0.04), 0.01, 'cscreen_foot', 'int_dark', n=1))
    for y, w in ((-0.66, 0.15), (0.66, 0.15), (0.0, 0.30), (0.37, 0.22)):
        W.append(prim.rbox((0.795 + 0.03 * (abs(y) / 0.8) ** 2, y, 0.905), (0.03, w, 0.034), 0.006, 'vent', 'black_gloss', n=1))
    W.append(prim.rbox((0.812, 0.0, 0.835), (0.03, 0.26, 0.055), 0.008, 'climate', 'int_piano', n=1))
    W.append(prim.rbox((0.83, 0.38, 0.74), (0.02, 0.36, 0.004), 0.001, 'glovebox_line', 'int_mid', n=1))
    # ---------------- steering column, stalks, pedals
    colp = np.array([HUB - AXIS * 0.02, HUB - AXIS * 0.30])
    W.append(prim.tube(colp, 0.052, 14, 'column', 'int_dark', caps=True, radii=[0.050, 0.062]))
    lat = np.array([0, 1.0, 0])
    for sgn in (-1, 1):
        b = HUB - AXIS * 0.085
        W.append(prim.tube(np.array([b + lat * sgn * 0.04, b + lat * sgn * 0.12 + AXIS * 0.01, b + lat * sgn * 0.155 + AXIS * 0.012]), 0.008, 8, 'stalk', 'int_piano', caps=True))
    for y, w, h, zc in ((YD + 0.06, 0.07, 0.055, 0.40), (YD - 0.10, 0.045, 0.11, 0.385)):
        W.append(prim.xform(prim.rbox((0, 0, 0), (0.012, w, h), 0.004, 'pedal', 'black_plastic', n=1), R=prim.rot('y', 25), t=(0.80, y, zc)))
        W.append(prim.tube(np.array([(0.805, y, zc), (0.87, y, zc + 0.16)]), 0.008, 6, 'pedal_arm', 'black_plastic', caps=False))
    # ---------------- centre console
    W.append(prim.xform(prim.rbox((0, 0, 0), (0.34, 0.225, 0.20), 0.03, 'console_bridge', 'int_dark', n=2), R=prim.rot('y', 24), t=(0.70, 0, 0.60)))
    W.append(prim.rbox((0.22, 0, 0.445), (0.80, 0.225, 0.37), 0.03, 'console', 'int_dark', n=2))
    W.append(prim.rbox((-0.24, 0, 0.615), (0.40, 0.215, 0.10), 0.03, 'armrest', 'int_mid', n=3))
    W.append(prim.rbox((-0.43, 0, 0.44), (0.16, 0.225, 0.36), 0.03, 'console_r', 'int_dark', n=2))
    W.append(prim.rbox((0.33, 0, 0.6305), (0.36, 0.17, 0.004), 0.0015, 'console_top', 'int_piano', n=1))
    cir = np.stack([np.cos(np.linspace(0, 2 * np.pi, 16, endpoint=False)), np.sin(np.linspace(0, 2 * np.pi, 16, endpoint=False))], -1) * 0.037
    for cy in (-0.043, 0.043):
        W.append(polyplate(cir, ((0.22, cy, 0.6332), (1, 0, 0), (0, 1, 0)), 'cup', 'black_matte'))
    W.append(prim.rbox((0.43, -0.03, 0.655), (0.05, 0.035, 0.05), 0.014, 'shifter', 'int_piano', n=2))
    # ---------------- seats
    W += seat(-0.05, YD, 0.47, name='seat_d'); W += seat(-0.05, -YD, 0.47, name='seat_p')
    W += rear_bench(side)
    # ---------------- door armrests (left; mirrored)
    for x0, x1 in ((0.02, 0.62), (-0.95, -0.42)):
        yy = float(np.nan_to_num(side((x0 + x1) / 2, 0.72), nan=0.86)) - D_DOOR
        L.append(prim.rbox(((x0 + x1) / 2, yy - 0.012, 0.715), (x1 - x0, 0.085, 0.06), 0.025, 'door_arm', 'int_mid', n=2))
        L.append(prim.rbox(((x0 + x1) / 2 + 0.12, yy + 0.012, 0.85), (0.11, 0.04, 0.022), 0.008, 'door_pull', 'chrome', n=1))
    # ---------------- interior mirror
    mc_ = np.array([0.35, 0.0, 1.272])
    n_ = _n(_n(np.array(EYE) - mc_) + np.array([-1.0, 0, 0]))
    ev = _n(np.array([0, 0, 1.0]) - n_ * n_[2]); eu = np.cross(ev, n_)
    W.append(prim.xform(prim.rbox((0, 0, 0), (0.215, 0.062, 0.028), 0.012, 'imirror_body', 'black_plastic', n=2), R=np.stack([eu, ev, n_], 1), t=mc_ - n_ * 0.0145))
    W.append(quad(mc_, eu, ev, 0.196, 0.045, 'imirror_glass', 'mirror'))
    Pg, Ng = skin_at(sk, 'T', 0.42, 0.0)
    W.append(prim.tube(np.array([mc_ - n_ * 0.02, Pg - Ng * 0.006]), 0.011, 8, 'imirror_stem', 'black_plastic', caps=False))
    st = steering()
    return L, W, st, dict(hub=tuple(HUB), axis=tuple(AXIS))
