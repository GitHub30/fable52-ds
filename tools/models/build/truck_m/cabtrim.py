"""Cab exterior trim: grille, headlamps, bumper inserts and fog lamps, steps, mirrors, wipers, handles, repeaters, plate."""
import math, numpy as np
from lib import *
import cab as C

PI = math.pi


def on_surf(fn, u, v, d=0.0, flip=False):
    """Point(s) on a parametric surface pushed outward by d along the normal."""
    u = np.atleast_1d(np.asarray(u, dtype=np.float64)); v = np.atleast_1d(np.asarray(v, dtype=np.float64))
    p = fn(u, v)
    n = surf_normals(fn, u, v, flip=flip)
    return p + n * d


def nrm_at(fn, u, v, flip=False):
    return surf_normals(fn, np.array([float(u)]), np.array([float(v)]), flip=flip)[0]


def slab(fn, pts2d, d0, d1, m, flip=False, maxseg=0.05):
    """Solid plate: 2D polygon (in the surface parameter space) between normal offsets d0 < d1."""
    poly = np.asarray(pts2d, dtype=np.float64)
    if poly_area(poly) < 0:
        poly = poly[::-1]
    poly = resample_closed(poly, maxseg)
    pv, tris = cdt(poly, [])
    idx = _match(pv, poly)
    a = on_surf(fn, pv[:, 0], pv[:, 1], d0, flip); b = on_surf(fn, pv[:, 0], pv[:, 1], d1, flip)
    n = len(pv)
    f = [tuple(int(i) for i in (t if flip else t[::-1])) for t in tris] + [tuple(int(i) + n for i in (t[::-1] if flip else t)) for t in tris]
    k = len(idx)
    for i in range(k):
        p = int(idx[i]); q = int(idx[(i + 1) % k])
        f.append((p, q, q + n, p + n) if not flip else (q, p, p + n, q + n))
    return Geo(np.vstack([a, b]), f, [m] * len(f))


def _match(pv, loop):
    d = np.linalg.norm(pv[None, :, :] - np.asarray(loop)[:, None, :], axis=2)
    return np.argmin(d, axis=1)


def ring_wall(fn, poly, d0, d1, m, flip=False, maxseg=0.03):
    """Tube wall following a closed (u,v) outline between normal offsets d0 and d1 (open ends): recess sides."""
    p = resample_closed(np.asarray(poly, dtype=np.float64), maxseg)
    a = on_surf(fn, p[:, 0], p[:, 1], d0, flip); b = on_surf(fn, p[:, 0], p[:, 1], d1, flip)
    k = len(p)
    f = [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)]
    g = Geo(np.vstack([a, b]), f, [m] * k)
    return g


def bowl(fn, u0, u1, v0, v1, d_front, depth, m, n=8):
    """Reflector bowl: rectangle (u0..u1, v0..v1) on surface fn, recessed d_front, deepened by `depth` in the middle."""
    us = np.linspace(u0, u1, n); vs = np.linspace(v0, v1, n)

    def f(u, v):
        u = np.asarray(u, dtype=np.float64); v = np.asarray(v, dtype=np.float64); u, v = np.broadcast_arrays(u, v)
        tu = (u - u0) / (u1 - u0) * 2 - 1; tv = (v - v0) / (v1 - v0) * 2 - 1
        d = d_front + depth * (1 - np.clip(tu ** 2, 0, 1) ** 1.6) * (1 - np.clip(tv ** 2, 0, 1) ** 1.6)
        p = fn(u, v); nn = surf_normals(fn, u.ravel(), v.ravel()).reshape(p.shape)
        return p - nn * d[..., None]
    return grid(f, us, vs, m=m, normals=False)


# ----------------------------------------------------------------------------- grille
G_OUT = rpoly([(-0.596, 0.912), (0.596, 0.912), (0.596, 1.280), (-0.596, 1.280)], [0.02, 0.02, 0.012, 0.012], 3)


def grille():
    S = C.S_cab
    out = []
    inner = offset_poly(G_OUT, -0.030)
    out.append(panel(S, G_OUT, [inner], None, None, m='black_gloss', maxseg=0.04, flange=0.065, offset=0.006, fillet=0.006))
    out.append(slab(S, offset_poly(G_OUT, 0.004), -0.075, -0.068, 'black_plastic', maxseg=0.08))
    # fine vertical fins (mesh) behind the bars
    for a in np.arange(-0.54, 0.55, 0.036):
        out.append(slab(S, [(a - 0.004, 0.94), (a + 0.004, 0.94), (a + 0.004, 1.252), (a - 0.004, 1.252)], -0.068, -0.030, 'black_satin', maxseg=0.4))
    for z in (0.985, 1.045, 1.105, 1.165, 1.225):
        out.append(slab(S, [(-0.566, z - 0.004), (0.566, z - 0.004), (0.566, z + 0.004), (-0.566, z + 0.004)], -0.068, -0.034, 'black_satin', maxseg=0.4))
    # three bright horizontal bars, the top one deepest
    bars = []
    for (z0, z1, w, d) in ((1.205, 1.248, 0.565, 0.010), (1.097, 1.133, 0.548, 0.004), (0.989, 1.022, 0.530, 0.0)):
        bar = rpoly([(-w, z0), (w, z0), (w, z1), (-w, z1)], [0.015, 0.015, 0.012, 0.012], 3)
        bars.append(slab(S, bar, -0.030, d, 'bezel_grey', maxseg=0.06))
    # plain blank badge plate on the top bar
    bars.append(slab(S, rpoly([(-0.10, 1.196), (0.10, 1.196), (0.10, 1.257), (-0.10, 1.257)], 0.026, 4), 0.006, 0.016, 'chrome_dark', maxseg=0.04))
    return join(out), join(bars)


# ----------------------------------------------------------------------------- headlamp (left unit)
HL_HIGH = ((0.762, 1.190), 0.050)
HL_LOW = ((0.762, 1.030), 0.066)
HL_TURN = rpoly([(0.872, 1.140), (C.A1 + 0.062, 1.140), (C.A1 + 0.062, 1.247), (0.872, 1.247)], 0.018, 3)
HL_POS = rpoly([(0.872, 0.953), (C.A1 + 0.062, 0.953), (C.A1 + 0.062, 1.124), (0.872, 1.124)], 0.018, 3)


def circ(c, r, n=20):
    return np.array([(c[0] + r * math.cos(2 * PI * i / n), c[1] + r * math.sin(2 * PI * i / n)) for i in range(n)])


def headlamp():
    S = C.S_cab
    hole = C.LAMP_HOLE
    det = []; clear = []; amber = []
    # bucket and inner walls
    det.append(slab(S, offset_poly(hole, 0.006), -0.150, -0.144, 'black_plastic', maxseg=0.05))
    det.append(ring_wall(S, offset_poly(hole, 0.002), -0.006, -0.150, 'black_plastic'))
    # bezel plate (dark chrome) with openings for the four elements
    hi_h = circ(HL_HIGH[0], HL_HIGH[1] + 0.012); lo_h = circ(HL_LOW[0], HL_LOW[1] + 0.012)
    bez = panel(S, offset_poly(hole, -0.002), [hi_h, lo_h, offset_poly(HL_TURN, 0.006), offset_poly(HL_POS, 0.006)], None, None,
                m='bezel_grey', maxseg=0.02, flange=0.03, offset=-0.022, fillet=0.004)
    det.append(bez)
    # round reflector bowls (high beam above, projector below)
    for (c, r), deep in ((HL_HIGH, 0.06), (HL_LOW, 0.05)):
        rr = r + 0.012
        p = on_surf(S, c[0], c[1], -0.024)[0]; n = nrm_at(S, c[0], c[1])
        det.append(lathe([(rr, 0.0), (rr * 0.92, -0.020), (rr * 0.70, -deep * 0.75), (rr * 0.35, -deep), (0.0, -deep - 0.004)], 24, tuple(n), tuple(p), m='reflector'))
        det.append(lathe([(rr + 0.004, 0.003), (rr, -0.004), (rr - 0.002, 0.001)], 24, tuple(n), tuple(p), m='chrome'))
    # projector module in the low-beam bowl
    (c, r) = HL_LOW
    p = on_surf(S, c[0], c[1], -0.030)[0]; n = nrm_at(S, c[0], c[1])
    det.append(lathe([(r * 0.66, -0.05), (r * 0.66, 0.0), (r * 0.60, 0.006), (r * 0.52, 0.004)], 20, tuple(n), tuple(p), m='chrome_dark'))
    clear.append(lathe([(r * 0.56, 0.0), (r * 0.50, 0.010), (r * 0.36, 0.019), (r * 0.18, 0.024), (0.0, 0.026)], 20, tuple(n), tuple(p), m='M_lens_clear'))
    # high-beam bulb shield + glass element
    (c, r) = HIGH = HL_HIGH
    p = on_surf(S, c[0], c[1], -0.055)[0]; n = nrm_at(S, c[0], c[1])
    clear.append(lathe([(0.0, 0.0), (0.016, 0.004), (0.020, 0.018), (0.016, 0.030), (0.0, 0.036)], 12, tuple(n), tuple(p), m='M_lens_clear'))
    det.append(lathe([(0.0, 0.040), (0.022, 0.034), (0.024, 0.026)], 12, tuple(n), tuple(p), m='chrome'))
    # position / DRL: faceted reflector with an L-shaped LED light guide
    a0, a1 = 0.878, C.A1 + 0.056
    det.append(bowl(S, a0, a1, 0.958, 1.119, 0.030, 0.035, 'reflector', 8))
    path = [(a1 - 0.012, 1.110), (a0 + 0.014, 1.110), (a0 + 0.014, 0.968)]
    path = fillet_path([(u, v, 0) for u, v in path], 0.02, 4)
    dense = resample_open(np.array(path)[:, :2], 0.015)
    pts = on_surf(S, dense[:, 0], dense[:, 1], -0.030)
    clear.append(tube([tuple(q) for q in pts], 0.0065, 6, 'M_lens_clear'))
    # turn signal: amber lens over a reflector
    det.append(bowl(S, 0.874, C.A1 + 0.060, 1.142, 1.245, 0.040, 0.028, 'reflector', 7))
    amber.append(panel(S, offset_poly(HL_TURN, -0.003), [], [0.92, 0.96, 1.0], [1.19], m='M_lens_amber', maxseg=0.02, flange=0, offset=-0.026))
    # outer clear cover
    cover = panel(S, offset_poly(hole, 0.0), [], [0.70, 0.80, 0.90, 0.96, 1.0, 1.03], [1.0, 1.1, 1.2], m='M_glass_clear', maxseg=0.02, flange=0, offset=-0.004)
    return join(det), join(clear), join(amber), cover


# ----------------------------------------------------------------------------- bumper inserts and fog lamps
def bumper_inserts():
    S = C.S_bump
    out = []
    # centre intake: recess with horizontal slats
    out.append(slab(S, offset_poly(C.INTAKE, 0.008), -0.082, -0.076, 'black_plastic'))
    out.append(ring_wall(S, offset_poly(C.INTAKE, 0.003), -0.004, -0.080, 'black_plastic'))
    for z in (0.512, 0.552, 0.592, 0.632):
        out.append(slab(S, [(-0.62, z - 0.007), (0.62, z - 0.007), (0.62, z + 0.007), (-0.62, z + 0.007)], -0.076, -0.030, 'black_satin', maxseg=0.3))
    # upper slot
    out.append(slab(S, offset_poly(C.SLOT, 0.006), -0.045, -0.040, 'black_plastic'))
    out.append(ring_wall(S, C.SLOT, -0.004, -0.044, 'black_plastic'))
    # plate bracket
    out.append(slab(S, [(-0.20, 0.50), (0.20, 0.50), (0.20, 0.63), (-0.20, 0.63)], -0.076, -0.012, 'steel_dark', maxseg=0.2))
    # black lower lip under the bumper
    lip = [(-1.20, 0.352), (1.20, 0.352), (1.20, 0.392), (-1.20, 0.392)]
    a_end = C.a_bump_side(0.255)
    lip = [(-a_end, 0.352), (a_end, 0.352), (a_end, 0.392), (-a_end, 0.392)]
    def S_lip(a, v):
        p = S(a, np.full(np.shape(a), 0.380) if np.ndim(a) else 0.380)
        p = np.array(p, dtype=np.float64)
        p[..., 2] = v
        return p
    out.append(slab(S_lip, lip, -0.012, 0.004, 'black_plastic', maxseg=0.08))
    # tow hook cover
    out.append(slab(S, rpoly([(-0.70, 0.73), (-0.62, 0.73), (-0.62, 0.79), (-0.70, 0.79)], 0.02, 2), 0.0, 0.004, 'black_plastic'))
    return join(out)


def fog_lamp():
    S = C.S_bump
    det = []
    det.append(slab(S, offset_poly(C.FOG, 0.006), -0.072, -0.066, 'black_plastic'))
    det.append(ring_wall(S, offset_poly(C.FOG, 0.002), -0.004, -0.070, 'black_plastic'))
    det.append(bowl(S, 0.752, 0.938, 0.511, 0.594, 0.020, 0.035, 'reflector', 7))
    p = on_surf(S, 0.845, 0.553, -0.05)[0]; n = nrm_at(S, 0.845, 0.553)
    det.append(lathe([(0.0, 0.0), (0.012, 0.0), (0.012, 0.012), (0.008, 0.020), (0.0, 0.022)], 10, tuple(n), tuple(p), m='lamp_white'))
    cover = panel(S, offset_poly(C.FOG, -0.002), [], [0.8, 0.86, 0.9], [0.55], m='M_glass_clear', maxseg=0.02, flange=0, offset=-0.006)
    return join(det), cover


# ----------------------------------------------------------------------------- side items
def step():
    """Entry step under the left door: recessed black housing between bumper end and arch, aluminium tread."""
    out = []
    xo = 1.112; xi = xo - 0.150
    s0, s1 = 0.268, 0.640
    zb, zt = 0.355, 0.716
    # back wall, top, front cheek
    out.append(box(xi - 0.012, xi, Y(s0), Y(s1), zb, zt, 'black_plastic'))
    out.append(box(xi, xo, Y(s0), Y(s1) + 0.02, zt - 0.012, zt, 'black_plastic'))
    out.append(box(xi, xo - 0.003, Y(s0), Y(s0) + 0.014, zb, zt, 'black_plastic'))
    # rear cheek following the arch
    arch = [(Y(s), z) for s, z in C.arch_pts(C.R_ARCH + 0.005, 180 - C.arch_ph(C.R_ARCH + 0.005, zt), 180 - C.arch_ph(C.R_ARCH + 0.005, zb + 0.02), 5)]
    cheek = [(Y(s1) + 0.03, zt)] + arch[::-1][:0] + [(arch[-1][0], zb + 0.02), (Y(s0 + 0.2), zb)]
    out.append(prism([(Y(s1) - 0.12, zb), (arch[-1][0], zb), ] + arch[::-1] + [(Y(s1) - 0.12, zt)], xi, xo - 0.004, 'black_plastic', plane='yz'))
    # tread with raised lip and the step lamp
    out.append(box(xi, xo + 0.002, Y(s0 + 0.014), Y(s1 - 0.06), 0.452, 0.474, 'alu_tread'))
    out.append(box(xo - 0.014, xo + 0.002, Y(s0 + 0.014), Y(s1 - 0.06), 0.444, 0.486, 'alu'))
    out.append(box(xi, xo, Y(s0 + 0.014), Y(s1 - 0.06), zb, zb + 0.012, 'black_plastic'))
    return join(out)


def mirror_head(w, h, d, r=0.035, m='black_plastic'):
    """Mirror housing centred at origin: glass faces +Y; returns (housing, glass face geo)."""
    prof = rrect(w, h, r, 4)
    body = prism(prof, -d, 0.0, m, plane='xz')
    bv = body.v
    back = bv[:, 1] < -d + 1e-6
    bv[back, 0] *= 0.82; bv[back, 2] *= 0.88
    inner = rrect(w - 0.020, h - 0.020, r - 0.008, 4)
    lip = prism(prof, 0.0, 0.006, m, plane='xz', holes=[inner])
    face = prism(inner, 0.001, 0.0025, 'mirror', plane='xz', cap0=False)
    face.f = [f for f in face.f if all(abs(face.v[i][1] - 0.0025) < 1e-6 for i in f)]
    face.m = ['mirror'] * len(face.f)
    return join([body, lip]), face


XS_M, SS_M = 1.330, 0.400      # mirror stay vertical tube: x, station


def mirror_stay():
    """Left mirror stay: upper arm from the A-pillar top, lower arm from the pillar foot, vertical bar."""
    out = []
    zt = 2.385; zb = 1.735
    s_top = float(C.s_df(zt)) - 0.035; s_bot = float(C.s_df(zb)) - 0.03
    x_top = float(C.hw(zt)) - 0.01; x_bot = float(C.hw(zb)) - 0.005
    path = fillet_path([(x_top, Y(s_top), zt), (XS_M - 0.05, Y(SS_M + 0.02), zt + 0.02), (XS_M, Y(SS_M), zt - 0.03),
                        (XS_M, Y(SS_M), zb + 0.06), (XS_M - 0.06, Y(SS_M + 0.01), zb), (x_bot, Y(s_bot), zb)], 0.06, 5)
    out.append(tube(path, 0.0145, 8, 'black_satin'))
    for (x, s, z) in ((x_top, s_top, zt), (x_bot, s_bot, zb)):
        out.append(cbox(x - 0.012, Y(s), z, 0.045, 0.07, 0.06, 'black_plastic'))
    return join(out)


def mirror_set(side):
    """Mirror heads for one side (+1 left / -1 right), faces aimed for the right-hand driver."""
    res = []
    yaw = 26.0 if side > 0 else 14.0
    for (w, h, d, zc, key, convex) in ((0.215, 0.370, 0.080, 2.165, 'main', False), (0.190, 0.190, 0.075, 1.855, 'sub', True)):
        hous, face = mirror_head(w, h, d)
        if convex:
            face.m = ['chrome'] * len(face.f)
        arm = tube([(-(w / 2 + 0.024), -0.025, 0.0), (-w / 4, -d * 0.6, 0.0)], 0.011, 6, 'black_satin')
        arm2 = tube([(-(w / 2 + 0.024), -0.025, h / 2 - 0.04), (-w / 4, -d * 0.6, h / 2 - 0.06)], 0.009, 6, 'black_satin') if not convex else Geo()
        M = Matrix.Translation((side * (XS_M + w / 2 + 0.026), Y(SS_M) + 0.012, zc)) @ Matrix.Rotation(math.radians(side * yaw), 4, 'Z') @ Matrix.Rotation(math.radians(-1.5), 4, 'X')
        g = join([arm, arm2])
        if side < 0:
            g = g.mirror()
        res.append((hous + g, face, M, key))
    return res


def under_mirrors():
    """Front under-view mirror on the left roof corner and the left side under-view mirror on the stay."""
    out = []
    c = np.array((0.98, Y(0.30), C.Z_ROOF + 0.04))
    n = np.array((-0.35, 0.55, -0.76)); n /= np.linalg.norm(n)
    out.append(lathe([(0.0, -0.045), (0.06, -0.040), (0.098, -0.016), (0.104, 0.0), (0.098, 0.004), (0.0, 0.004)], 18, tuple(n), tuple(c), m='black_plastic'))
    out.append(lathe([(0.0, 0.012), (0.06, 0.009), (0.093, 0.0045)], 18, tuple(n), tuple(c), m='chrome'))
    arm = fillet_path([(0.90, Y(0.75), C.Z_ROOF - 0.002), (0.98, Y(0.55), C.Z_ROOF + 0.06), (1.0, Y(0.36), C.Z_ROOF + 0.07), tuple(c - n * 0.04)], 0.05, 4)
    out.append(tube(arm, 0.011, 6, 'black_satin'))
    out.append(cbox(0.90, Y(0.76), C.Z_ROOF + 0.004, 0.06, 0.08, 0.016, 'black_plastic'))
    # side under-view mirror (round, convex) at the foot of the left stay
    c2 = np.array((XS_M + 0.07, Y(SS_M) - 0.10, 1.73))
    n2 = np.array((-0.55, -0.15, -0.82)); n2 /= np.linalg.norm(n2)
    out.append(lathe([(0.0, -0.04), (0.055, -0.035), (0.085, -0.012), (0.09, 0.0), (0.085, 0.004), (0.0, 0.004)], 18, tuple(n2), tuple(c2), m='black_plastic'))
    out.append(lathe([(0.0, 0.010), (0.05, 0.007), (0.080, 0.004)], 18, tuple(n2), tuple(c2), m='chrome'))
    out.append(tube([(XS_M, Y(SS_M), 1.80), tuple(c2 - n2 * 0.035)], 0.010, 6, 'black_satin'))
    return join(out)


def wipers():
    out = []
    S = C.S_cab
    for xp, L in ((-0.50, 0.78), (0.22, 0.74)):
        piv = on_surf(S, xp, 1.700, 0.010)[0]
        nn = nrm_at(S, xp, 1.70)
        out.append(cyl(0.020, 0.028, 10, tuple(nn), tuple(piv - nn * 0.01), m='black_plastic'))
        a_pts = [(xp, 1.700), (xp + 0.10, 1.725), (xp + L * 0.55, 1.752)]
        arm = [tuple(on_surf(S, a, z, 0.032 - 0.012 * i)[0]) for i, (a, z) in enumerate(a_pts)]
        out.append(sweep([(-0.009, -0.004), (0.009, -0.004), (0.006, 0.004), (-0.006, 0.004)], arm, 'black_satin', up=tuple(nn)))
        b0 = (xp + 0.06, 1.745); b1 = (xp + L, 1.772)
        bl = [tuple(on_surf(S, b0[0] + (b1[0] - b0[0]) * t, b0[1] + (b1[1] - b0[1]) * t, 0.004)[0]) for t in np.linspace(0, 1, 7)]
        out.append(sweep([(-0.004, 0.0), (0.004, 0.0), (0.007, 0.012), (0.0, 0.019), (-0.007, 0.012)], bl, 'black_satin', up=tuple(nn)))
        mid = on_surf(S, xp + L * 0.55, 1.752, 0.014)[0]
        out.append(cbox(mid[0], mid[1], mid[2], 0.05, 0.02, 0.022, 'black_plastic'))
    # black cowl strip (wiper pivot cover) under the windscreen
    out.append(slab(S, rpoly([(-0.90, 1.668), (0.90, 1.668), (0.90, 1.712), (-0.90, 1.712)], 0.01, 2), 0.0, 0.004, 'black_plastic', maxseg=0.1))
    for x in (-0.3, 0.45):
        p = on_surf(S, x, 1.690, 0.006)[0]
        out.append(cbox(p[0], p[1], p[2], 0.03, 0.016, 0.012, 'black_satin'))
    return join(out)


def door_handle():
    """Recessed vertical pull handle with key cylinder (left door)."""
    S = C.S_side
    h = C.HANDLE
    out = [slab(S, offset_poly(h, 0.006), -0.040, -0.034, 'black_plastic')]
    out.append(ring_wall(S, offset_poly(h, 0.002), -0.002, -0.038, 'black_plastic'))
    out.append(slab(S, rpoly([(1.192, 1.470), (1.226, 1.470), (1.226, 1.610), (1.192, 1.610)], 0.012, 3), -0.034, 0.003, 'black_satin'))
    p = on_surf(S, 1.208, 1.43, 0.0)[0]
    out.append(cyl(0.011, 0.006, 12, 'x', tuple(p), m='chrome'))
    out.append(cyl(0.007, 0.0065, 8, 'x', tuple(p + np.array([0.0005, 0, 0])), m='black_gloss'))
    return join(out)


def side_repeater():
    S = C.S_side
    base = slab(S, offset_poly(C.REP, 0.004), 0.0, 0.006, 'black_gloss')
    lens = slab(S, C.REP, 0.006, 0.017, 'M_lens_amber')
    return base, lens


def grab_handles():
    """Vertical exterior grab handles on the A-pillar corners and the drip rails over the doors."""
    out = []
    S = C.S_cab
    a = C.A1 + C.ARC * 0.55
    pts = [tuple(on_surf(S, a, z, d)[0]) for z, d in ((1.80, 0.0), (1.83, 0.045), (2.20, 0.045), (2.23, 0.0))]
    out.append(tube(fillet_path(pts, 0.025, 3), 0.013, 8, 'black_satin'))
    for z in (1.80, 2.23):
        out.append(cbox(*on_surf(S, a, z, 0.005)[0], 0.035, 0.035, 0.035, 'black_plastic'))
    # drip rail along the door top
    ss = np.linspace(float(C.s_df(2.40)) + 0.02, C.S_BACK - 0.08, 18)
    path = [tuple(on_surf(C.S_side, s, 2.432, 0.006)[0]) for s in ss]
    out.append(sweep([(-0.006, -0.008), (0.006, -0.008), (0.008, 0.006), (-0.004, 0.008)], path, 'black_satin', up=(0, 0, 1)))
    return join(out)


def plate_front():
    import bed as BD
    plate, back = BD.number_plate(0.0, Y(0.0), 0.565, facing=-1)
    return plate, back


def build():
    gr, bars = grille()
    emit(gr, 'grille', 'Details', td=1.3, sharp=35)
    emit(bars, 'grille_bars', 'Details', td=1.4, sharp=35, bevel=0.003)
    det, clear, amber, cover = headlamp()
    emit_lr(det, 'headlamp', 'Details', td=2.2, sharp=40)
    emit_lr(clear, 'headlamp_clear', 'Glass')
    emit_lr(amber, 'headlamp_amber', 'Glass')
    emit_lr(cover, 'headlamp_cover', 'Glass')
    emit(bumper_inserts(), 'bumper_inserts', 'Details', td=0.9, sharp=40)
    fd, fc = fog_lamp()
    emit_lr(fd, 'fog_lamp', 'Details', td=1.5)
    emit_lr(fc, 'fog_cover', 'Glass')
    emit_lr(step(), 'step', 'Details', td=1.0, bevel=0.003)
    emit_lr(mirror_stay(), 'mirror_stay', 'Details', td=0.8)
    for side in (1, -1):
        for hous, face, M, key in mirror_set(side):
            o = emit(hous, f'mirror_{key}_{"L" if side > 0 else "R"}', 'Details', td=1.0, bevel=0.004, sharp=50)
            o.matrix_world = M
            o2 = emit(face, f'mirrorface_{key}_{"L" if side > 0 else "R"}', 'Details', td=0.3, recalc=False, sharp=None)
            o2.matrix_world = M
    emit(under_mirrors(), 'under_mirrors', 'Details', td=0.8)
    emit(wipers(), 'wipers', 'Details', td=0.8)
    emit_lr(door_handle(), 'door_handle', 'Details', td=1.2)
    base, lens = side_repeater()
    emit_lr(base, 'side_rep_base', 'Details', td=1.0)
    emit_lr(lens, 'side_rep_lens', 'Glass')
    emit_lr(grab_handles(), 'grab_handles', 'Details', td=0.8)
    plate, back = plate_front()
    emit(plate, 'plate_front', 'Details', td=5.0, recalc=False, sharp=None)
    emit(back, 'plate_front_back', 'Details', td=0.4)
