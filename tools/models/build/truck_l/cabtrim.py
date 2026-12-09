"""Cab exterior trim: grille, bumper inserts, lamp units, steps, mirrors, wipers, handles, visor, markers."""
import math, numpy as np
from lib import *
import cab as C
import box as BX

PI = math.pi


def on_surf(fn, u, v, d=0.0, flip=False):
    """Point(s) on a parametric surface pushed outward by d along the normal."""
    u = np.atleast_1d(np.asarray(u, dtype=np.float64)); v = np.atleast_1d(np.asarray(v, dtype=np.float64))
    p = fn(u, v)
    n = surf_normals(fn, u, v, flip=flip)
    return p + n * d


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


def front_y(x, depth=0.0):
    """Blender Y of the lower cab front surface at lateral x, pushed back by depth."""
    return Y(C.SF_LOW + C.CR_LOW * (np.asarray(x) / C.A1L) ** 2 + depth)


def warp_front(g, depth0=0.0):
    """Geo built with y = depth behind the lid surface (negative = proud) -> follow the crowned cab front."""
    g.v[:, 1] = front_y(g.v[:, 0], g.v[:, 1] + depth0)
    return g


HEX_OUT = [(-0.764, 1.186), (-0.838, 1.405), (-0.640, 1.700), (0.640, 1.700), (0.838, 1.405), (0.764, 1.186)]


def hex_at(z, inset=0.0):
    """Half width of the grille hexagon at height z."""
    if z >= 1.405:
        w = 0.838 + (0.640 - 0.838) * (z - 1.405) / (1.700 - 1.405)
    else:
        w = 0.764 + (0.838 - 0.764) * (z - 1.186) / (1.405 - 1.186)
    return w - inset


def grille():
    out = []
    # hexagon frame
    outer = rpoly(HEX_OUT, [0.02, 0.05, 0.05, 0.05, 0.05, 0.02], 4)
    outer = offset_poly(outer, -0.006)
    inner = offset_poly(outer, -0.034)
    fr = prism(outer, -0.012, 0.045, 'black_gloss', holes=[inner], plane='xz')
    out.append(warp_front(fr))
    # dark mesh backing
    back = prism(offset_poly(outer, -0.01), 0.075, 0.08, 'black_plastic', plane='xz')
    out.append(warp_front(back))
    # thin horizontal slats
    for z in np.arange(1.245, 1.67, 0.05):
        w = hex_at(z, 0.045)
        out.append(warp_front(box(-w, w, 0.02, 0.06, z - 0.007, z + 0.007, 'black_satin')))
    # centre uprights
    for x in (-0.28, 0.28):
        out.append(warp_front(box(x - 0.008, x + 0.008, 0.03, 0.07, 1.22, 1.66, 'black_satin')))
    return join(out)


def grille_bars():
    """The two big bright chevron bars of the grille."""
    out = []
    prof = [(-0.012, -0.056), (0.014, -0.056), (0.030, -0.044), (0.036, 0.0), (0.030, 0.044), (0.014, 0.056), (-0.012, 0.056)]
    for (zc, rise, wc, we) in ((1.515, 0.110, 0.45, 0.715), (1.285, 0.100, 0.50, 0.765)):
        path = [(-we, 0.0, zc + rise), (-wc, 0.0, zc), (wc, 0.0, zc), (we, 0.0, zc + rise)]
        path = fillet_path(path, 0.05, 4)
        dense = []
        for i in range(len(path) - 1):
            a = np.array(path[i]); b = np.array(path[i + 1])
            k = max(1, int(np.linalg.norm(b - a) / 0.18))
            for j in range(k):
                dense.append(tuple(a + (b - a) * j / k))
        dense.append(path[-1])
        g = sweep(prof, dense, 'chrome_dark', up=(0, 0, 1))
        g.v[:, 1] += 0.004
        out.append(warp_front(g))
    return join(out)


def bumper_inserts():
    out = []
    # centre intake: recessed black panel with slats and a centre block
    def Bp(a, z, d):
        return on_surf(C.S_bump, a, z, -d)
    intake = rpoly([(-0.560, 0.660), (0.560, 0.660), (0.640, 0.800), (0.690, 1.060), (-0.690, 1.060), (-0.640, 0.800)], [0.03, 0.03, 0.02, 0.03, 0.03, 0.02], 3)
    out.append(slab(C.S_bump, offset_poly(intake, 0.01), -0.075, -0.07, 'black_plastic'))
    for z in (0.74, 0.83, 0.92, 1.0):
        w = 0.60 if z < 0.8 else 0.66
        out.append(slab(C.S_bump, [(-w, z - 0.012), (w, z - 0.012), (w, z + 0.012), (-w, z + 0.012)], -0.07, -0.022, 'black_satin'))
    out.append(slab(C.S_bump, rpoly([(-0.10, 0.70), (0.10, 0.70), (0.15, 0.86), (-0.15, 0.86)], 0.012, 2), -0.07, -0.012, 'black_plastic'))
    out.append(slab(C.S_bump, rpoly([(-0.045, 0.745), (0.045, 0.745), (0.045, 0.815), (-0.045, 0.815)], 0.01, 2), -0.012, -0.009, 'black_gloss'))
    # lower slots
    for sx in (-1, 1):
        sl = rpoly([(0.285, 0.465), (0.585, 0.465), (0.600, 0.560), (0.270, 0.560)], 0.018, 3) * np.array([sx, 1])
        out.append(slab(C.S_bump, offset_poly(sl, 0.008), -0.06, -0.055, 'black_plastic'))
        for z in (0.495, 0.53):
            out.append(slab(C.S_bump, [(sx * 0.29, z - 0.006), (sx * 0.59, z - 0.006), (sx * 0.59, z + 0.006), (sx * 0.29, z + 0.006)], -0.055, -0.02, 'black_satin'))
    # dark fill between lid bottom and bumper top
    out.append(box(-0.99, 0.99, Y(0.062), Y(0.085), 1.13, 1.215, 'black_satin'))
    # front under-run bar and tow eye cover
    out.append(box(-0.95, 0.95, Y(0.10), Y(0.20), 0.245, 0.33, 'chassis'))
    return join(out)


def lamp_unit():
    """Left headlamp unit in the bumper corner. Returns (details geo, dict of glass geos)."""
    S = C.S_bump
    hole = rpoly([(0.842, 0.452), (1.168, 0.452), (1.168, 0.935), (0.842, 0.935)], 0.035, 4)
    up = rpoly([(0.868, 0.662), (1.142, 0.662), (1.142, 0.910), (0.868, 0.910)], 0.028, 4)
    lo = rpoly([(0.868, 0.478), (1.142, 0.478), (1.142, 0.618), (0.868, 0.618)], 0.026, 4)
    out = []
    gu = np.concatenate([[0.9, 1.0], C.A1B + np.linspace(0, 0.1, 5)])
    bez = panel(S, offset_poly(hole, -0.002), [up, lo], None, None, m='bezel_grey', maxseg=0.03, flange=0.035, offset=-0.006, fillet=0.004)
    # housing bucket behind everything
    out.append(slab(S, offset_poly(hole, 0.004), -0.135, -0.128, 'black_plastic'))
    # upper reflector bowl
    def bowl(u0, u1, z0, z1, depth, m, n=7):
        us = np.linspace(u0, u1, n); zs = np.linspace(z0, z1, n)
        def fn(u, v):
            u = np.asarray(u, dtype=np.float64); v = np.asarray(v, dtype=np.float64); u, v = np.broadcast_arrays(u, v)
            tu = (u - u0) / (u1 - u0) * 2 - 1; tv = (v - z0) / (z1 - z0) * 2 - 1
            d = 0.028 + depth * (1 - np.clip(tu ** 2, 0, 1) ** 1.5) * (1 - np.clip(tv ** 2, 0, 1) ** 1.5)
            p = S(u, v); nrm = surf_normals(S, u.ravel(), v.ravel()).reshape(p.shape)
            return p - nrm * d[..., None]
        g = grid(fn, us, zs, m=m, normals=False)
        return g
    out.append(bowl(0.862, 1.148, 0.656, 0.916, 0.085, 'reflector', 9))
    # projector module (lower outer part of the upper section) and main LED reflector module
    def module(a, z, r, d0, m_ring='chrome', depth=0.06):
        p = on_surf(S, a, z, -d0)[0]
        n = surf_normals(S, np.array([a]), np.array([z]))[0]
        ring = lathe([(r * 1.28, -depth), (r * 1.28, 0.0), (r * 1.05, 0.008), (r * 1.0, -0.004), (r * 1.0, -depth)], 16, tuple(n), tuple(p), m=m_ring)
        lens = lathe([(r, -0.006), (r * 0.92, 0.004), (r * 0.72, 0.014), (r * 0.40, 0.021), (0.0, 0.024)], 16, tuple(n), tuple(p), m='M_lens_clear')
        return ring, lens
    ring, plens = module(1.082, 0.728, 0.038, 0.035)
    out.append(ring)
    ring2, mlens = module(0.955, 0.812, 0.040, 0.050, m_ring='chrome', depth=0.05)
    out.append(ring2)
    # L-shaped position light guide (outboard edge and bottom edge of the upper section)
    path2 = fillet_path([(1.126, 0.895, 0), (1.126, 0.682, 0), (0.892, 0.682, 0)], 0.025, 4)
    dense = resample_open(np.array(path2)[:, :2], 0.03)
    pts = on_surf(S, dense[:, 0], dense[:, 1], -0.020)
    drl = tube([tuple(p) for p in pts], 0.0075, 6, 'M_lens_clear')
    pts2 = on_surf(S, dense[:, 0], dense[:, 1], -0.027)
    out.append(tube([tuple(p) for p in pts2], 0.011, 6, 'chrome'))
    # lower section: amber turn signal (outboard) + fog lamp (inboard), fluted reflectors
    out.append(bowl(0.862, 1.002, 0.472, 0.624, 0.045, 'reflector', 6))
    out.append(bowl(1.008, 1.148, 0.472, 0.624, 0.045, 'reflector', 6))
    out.append(slab(S, [(1.002, 0.474), (1.008, 0.474), (1.008, 0.622), (1.002, 0.622)], -0.07, -0.012, 'bezel_grey'))
    pb = on_surf(S, 1.078, 0.548, -0.05)[0]; nb = surf_normals(S, np.array([1.078]), np.array([0.548]))[0]
    out.append(lathe([(0.012, -0.02), (0.012, 0.012), (0.008, 0.022), (0.0, 0.025)], 8, tuple(nb), tuple(pb), m='amber_plastic'))
    pf = on_surf(S, 0.935, 0.548, -0.05)[0]; nf = surf_normals(S, np.array([0.935]), np.array([0.548]))[0]
    out.append(lathe([(0.014, -0.02), (0.014, 0.012), (0.009, 0.022), (0.0, 0.025)], 8, tuple(nf), tuple(pf), m='white_plastic'))
    # lenses / covers
    cover_up = panel(S, offset_poly(up, 0.002), [], [0.92, 1.0, 1.075, 1.11], [0.72, 0.80, 0.86], m='M_glass_clear', maxseg=0.03, flange=0, offset=-0.012)
    amber = panel(S, rpoly([(1.008, 0.478), (1.144, 0.478), (1.144, 0.618), (1.008, 0.618)], 0.02, 3), [], [1.04, 1.075, 1.11], [0.55], m='M_lens_amber', maxseg=0.03, flange=0, offset=-0.014)
    fog = panel(S, rpoly([(0.866, 0.478), (1.002, 0.478), (1.002, 0.618), (0.866, 0.618)], 0.02, 3), [], [0.93], [0.55], m='M_glass_clear', maxseg=0.03, flange=0, offset=-0.014)
    glass = {'cover': join([cover_up, fog]), 'clear': join([plens, mlens, drl]), 'amber': amber}
    return bez, join(out), glass


def step():
    """Cab entry step (left): recessed black housing, aluminium tread, lamp, painted lower skirt."""
    out = []; paint = []
    s0, s1 = 0.232, 0.665
    xi, xo = 1.135, 1.240
    # back wall and cheeks
    out.append(box(xi - 0.01, xi, Y(s0), Y(s1), 0.47, 0.80, 'black_plastic'))
    out.append(box(xi, xo - 0.004, Y(s0), Y(s0) + 0.012, 0.47, 0.80, 'black_plastic'))
    arch = []
    for ph in np.linspace(14, 27, 4):
        arch.append((Y(C.WHEEL_S - 0.635 * math.cos(math.radians(ph))), C.WHEEL_Z + 0.635 * math.sin(math.radians(ph))))
    cheek = [(Y(s1 - 0.04), 0.47)] + arch + [(Y(s1 - 0.06), 0.80)]
    out.append(prism(cheek, xi, xo - 0.003, 'black_plastic', plane='yz'))
    out.append(box(xi, xo, Y(s0), Y(s1 + 0.03), 0.795, 0.81, 'black_plastic'))
    # upper flush cover panel with lamp
    out.append(box(xo - 0.035, xo - 0.004, Y(s0 + 0.012), Y(s1 - 0.05), 0.64, 0.795, 'black_plastic'))
    out.append(box(xo - 0.006, xo + 0.002, Y(0.44), Y(0.52), 0.685, 0.755, 'lamp_white'))
    out.append(box(xo - 0.008, xo, Y(0.432), Y(0.528), 0.677, 0.763, 'black_gloss'))
    out.append(box(xo - 0.006, xo + 0.003, Y(0.262), Y(0.30), 0.70, 0.745, 'amber_plastic'))
    # tread plate with raised front lip
    out.append(box(xi, xo + 0.002, Y(s0 + 0.012), Y(s1 - 0.045), 0.478, 0.502, 'alu_tread'))
    out.append(box(xo - 0.012, xo + 0.002, Y(s0 + 0.012), Y(s1 - 0.045), 0.47, 0.512, 'alu'))
    # painted lower skirt
    sk = [(Y(s0 - 0.01), 0.300), (Y(0.60), 0.300), (Y(0.63), 0.335), (Y(s1 - 0.04), 0.468), (Y(s0 - 0.01), 0.468)]
    paint.append(prism(rpoly(sk, [0.0, 0.03, 0.03, 0.0, 0.0], 3), 1.19, 1.245, 'paint', plane='yz'))
    return join(out), join(paint)


def mirror_head(w, h, d, r=0.035, m='black_plastic'):
    """Mirror housing centred at origin: glass faces +Y; returns (housing, glass face geo)."""
    prof = rrect(w, h, r, 4)
    body = prism(prof, -d, 0.0, m, plane='xz')
    # rounded back: taper the far side
    bv = body.v
    back = bv[:, 1] < -d + 1e-6
    bv[back, 0] *= 0.80; bv[back, 2] *= 0.86
    inner = rrect(w - 0.020, h - 0.020, r - 0.008, 4)
    lip = prism(prof, 0.0, 0.006, m, plane='xz', holes=[inner])
    face = prism(inner, 0.001, 0.0025, 'mirror', plane='xz', cap0=False)
    face.f = [f for f in face.f if all(abs(face.v[i][1] - 0.0025) < 1e-6 for i in f)]
    face.m = ['mirror'] * len(face.f)
    return join([body, lip]), face


def mirrors():
    """Left mirror assembly: stay, main mirror, wide-angle mirror. Returns (stay geo, [(housing, face, matrix)...])"""
    out = []
    xs, ss = 1.385, 0.300
    ZT = C.Z_TOP
    top = (1.125, Y(0.475), ZT - 0.055); bot = (1.225, Y(0.215), 2.005)
    stay = fillet_path([top, (1.26, Y(0.38), ZT), (xs, Y(ss), ZT), (xs, Y(ss), 2.10), (xs - 0.03, Y(ss - 0.02), 2.02), bot], 0.07, 5)
    out.append(tube(stay, 0.0145, 8, 'black_satin'))
    # brackets
    out.append(cbox(1.112, Y(0.478), ZT - 0.058, 0.05, 0.09, 0.05, 'black_plastic'))
    out.append(cbox(1.222, Y(0.215), 2.000, 0.07, 0.07, 0.035, 'black_plastic'))
    # brace from A pillar mid to the stay
    out.append(tube([(1.165, Y(0.40), 2.42), (xs, Y(ss), 2.46)], 0.010, 6, 'black_satin'))
    return join(out)


def mirror_set(side):
    """Mirror heads for one side (+1 left / -1 right) with the faces aimed for the right-hand driver."""
    res = []
    xs, ss = 1.385, 0.300
    yaw = 32.0 if side > 0 else 22.0
    for (w, h, d, zc, key, convex) in ((0.205, 0.365, 0.085, 2.635, 'main', False), (0.195, 0.205, 0.08, 2.315, 'sub', True)):
        hous, face = mirror_head(w, h, d)
        if convex:
            face.m = ['chrome'] * len(face.f)
        # clamp arm from the stay to the back of the head
        arm = tube([(-(w / 2 + 0.035), -0.03, 0.0), (-w / 4, -d * 0.6, 0.0)], 0.011, 6, 'black_satin')
        M = Matrix.Translation((side * (xs + w / 2 + 0.035), Y(ss) + 0.015, zc)) @ Matrix.Rotation(math.radians(side * yaw), 4, 'Z') @ Matrix.Rotation(math.radians(-2.0), 4, 'X')
        if side < 0:
            arm = arm.mirror()
        res.append((hous + arm, face, M, key))
    return res


def under_mirror():
    """Kerb-view (under) mirror at the front-left top corner."""
    out = []
    c = np.array((1.04, Y(0.105), C.Z_TOP - 0.035))
    n = np.array((-0.50, 0.42, -0.76)); n /= np.linalg.norm(n)
    out.append(lathe([(0.0, -0.045), (0.06, -0.04), (0.105, -0.015), (0.112, 0.0), (0.105, 0.004), (0.0, 0.004)], 16, tuple(n), tuple(c), m='black_plastic'))
    out.append(lathe([(0.0, 0.012), (0.06, 0.009), (0.100, 0.0045)], 16, tuple(n), tuple(c), m='chrome'))
    arm = fillet_path([(1.112, Y(0.46), C.Z_TOP - 0.04), (1.16, Y(0.30), C.Z_TOP + 0.02), (1.10, Y(0.14), C.Z_TOP + 0.02), tuple(c - n * 0.04)], 0.05, 4)
    out.append(tube(arm, 0.011, 6, 'black_satin'))
    return join(out)


def wipers():
    out = []
    S = C.S_up
    for xp in (-0.80, -0.20, 0.42):
        piv = on_surf(S, xp, 2.045, 0.012)[0]
        out.append(cyl(0.022, 0.03, 10, (0, -0.94, 0.34), tuple(piv - np.array([0, -0.012, 0.004])), m='black_plastic'))
        # arm: from the pivot up-right along the glass
        a_pts = [(xp, 2.045), (xp + 0.10, 2.075), (xp + 0.42, 2.135)]
        arm = [tuple(on_surf(S, a, z, 0.03 - 0.012 * i)[0]) for i, (a, z) in enumerate(a_pts)]
        out.append(sweep([(-0.009, -0.004), (0.009, -0.004), (0.006, 0.004), (-0.006, 0.004)], arm, 'black_satin', up=(0, -0.94, 0.34)))
        # blade
        b0 = (xp + 0.10, 2.118); b1 = (xp + 0.72, 2.150)
        bl = [tuple(on_surf(S, b0[0] + (b1[0] - b0[0]) * t, b0[1] + (b1[1] - b0[1]) * t, 0.004)[0]) for t in np.linspace(0, 1, 6)]
        out.append(sweep([(-0.004, 0.0), (0.004, 0.0), (0.007, 0.012), (0.0, 0.018), (-0.007, 0.012)], bl, 'black_satin', up=(0, -0.94, 0.34)))
        mid = on_surf(S, xp + 0.42, 2.135, 0.012)[0]
        out.append(cbox(mid[0], mid[1], mid[2], 0.05, 0.02, 0.022, 'black_plastic'))
    # washer nozzles on the cowl
    for x in (-0.5, 0.1, 0.7):
        p = on_surf(S, x, 2.032, 0.004)[0]
        out.append(cbox(p[0], p[1] - 0.012, p[2] - 0.012, 0.03, 0.02, 0.012, 'black_plastic'))
    return join(out)


def door_handle():
    """Recessed vertical pull handle (left door)."""
    S = C.S_side
    hole = rpoly([(1.165, 1.660), (1.285, 1.660), (1.285, 1.930), (1.165, 1.930)], 0.02, 3)
    out = [slab(S, offset_poly(hole, 0.006), -0.040, -0.034, 'black_plastic')]
    # recess walls
    ring = panel(S, offset_poly(hole, 0.004), [offset_poly(hole, -0.004)], None, None, m='black_plastic', maxseg=0.04, flange=0.036, fillet=0.001, offset=0.0015)
    ring.vn = None
    out.append(ring)
    out.append(slab(S, rpoly([(1.205, 1.672), (1.262, 1.672), (1.262, 1.918), (1.205, 1.918)], 0.012, 3), -0.012, 0.004, 'black_satin'))
    p = on_surf(S, 1.185, 1.700, -0.03)[0]
    out.append(cyl(0.012, 0.004, 10, 'x', tuple(p), m='chrome'))
    return join(out)


def side_repeater():
    """Side turn signal repeater on the door front (left). Returns (base, lens)."""
    S = C.S_side
    shape = rpoly([(0.372, 1.272), (0.482, 1.272), (0.482, 1.332), (0.372, 1.332)], 0.012, 3)
    base = slab(S, offset_poly(shape, 0.004), 0.0, 0.006, 'chrome')
    lens = slab(S, shape, 0.006, 0.018, 'M_lens_amber')
    return base, lens


def visor_and_roof_bits():
    out = []
    S = C.S_up
    # slim visor / drip moulding along the top of the windscreen, wrapping the corners
    aa = np.concatenate([np.linspace(-(C.A1U + C.ARC_U + 0.06), -C.A1U, 8)[:-1], np.linspace(-C.A1U, C.A1U, 13)[:-1], np.linspace(C.A1U, C.A1U + C.ARC_U + 0.06, 8)])
    zz = np.full(len(aa), C.Z_TOP - 0.008)
    p = on_surf(S, aa, zz, 0.0); n = surf_normals(S, aa, zz)
    v = []; f = []
    prof = [(0.0, 0.016), (0.085, -0.012), (0.09, -0.022), (0.0, -0.014)]
    k = len(prof)
    for i in range(len(aa)):
        nh = n[i].copy(); nh[2] = 0; nh /= np.linalg.norm(nh)
        for (d, dz) in prof:
            v.append(p[i] + nh * d + np.array([0, 0, dz]))
    for i in range(len(aa) - 1):
        for j in range(k):
            j2 = (j + 1) % k
            f.append((i * k + j, (i + 1) * k + j, (i + 1) * k + j2, i * k + j2))
    f.append(tuple(range(k))); f.append(tuple(range((len(aa) - 1) * k, len(aa) * k))[::-1])
    out.append(Geo(v, f, ['black_plastic'] * len(f)))
    # black seal between cab roof edge and deflector base
    # roof marker lamps (amber, opaque) at the front corners of the roof and antenna
    for sx in (-1, 1):
        out.append(cbox(sx * 0.93, Y(0.52), C.Z_TOP + 0.062, 0.13, 0.05, 0.03, 'black_plastic'))
        out.append(cbox(sx * 0.93, Y(0.508), C.Z_TOP + 0.066, 0.11, 0.036, 0.026, 'amber_plastic'))
    for x in (-0.16, 0.0, 0.16):
        out.append(cbox(x, Y(0.472), C.Z_TOP + 0.058, 0.075, 0.035, 0.024, 'amber_plastic'))
        out.append(cbox(x, Y(0.482), C.Z_TOP + 0.055, 0.09, 0.045, 0.026, 'black_plastic'))
    out.append(tube([(1.06, Y(0.62), C.Z_TOP + 0.03), (1.08, Y(0.72), C.Z_TOP + 0.50)], 0.004, 5, 'black_satin'))
    out.append(cyl(0.014, 0.04, 8, 'z', (1.06, Y(0.62), C.Z_TOP), m='black_plastic'))
    # lid grab handles under the windscreen
    for sx in (-1, 1):
        pts = [(sx * 0.46, 0.0, 1.935), (sx * 0.46, -0.03, 1.935), (sx * 0.60, -0.03, 1.935), (sx * 0.60, 0.0, 1.935)]
        g = tube(fillet_path(pts, 0.015, 3), 0.009, 6, 'black_satin')
        out.append(warp_front(g))
    return join(out)


def corner_vent():
    S = C.S_low
    vent = rpoly([(1.035, 1.250), (1.090, 1.250), (1.090, 1.345), (1.035, 1.345)], 0.012, 3)
    out = [slab(S, offset_poly(vent, 0.004), -0.02, -0.014, 'black_plastic')]
    for z in (1.275, 1.298, 1.321):
        out.append(slab(S, [(1.037, z - 0.004), (1.088, z - 0.004), (1.088, z + 0.004), (1.037, z + 0.004)], -0.014, -0.003, 'black_satin'))
    return join(out)


def build():
    emit(grille(), 'grille', 'Details', td=1.3, bevel=0.003, sharp=35)
    emit(grille_bars(), 'grille_bars', 'Details', td=1.4, sharp=28)
    emit(bumper_inserts(), 'bumper_inserts', 'Details', td=0.9, sharp=40)
    bez, d, gl = lamp_unit()
    emit_lr(bez, 'lamp_bezel', 'Details', td=2.0)
    emit_lr(d, 'lamp_unit', 'Details', td=2.0, sharp=35)
    emit_lr(gl['cover'], 'lamp_cover', 'Glass')
    emit_lr(gl['clear'], 'lamp_clear', 'Glass')
    emit_lr(gl['amber'], 'lamp_amber', 'Glass')
    st, sk = step()
    emit_lr(st, 'step', 'Details', td=1.0, bevel=0.003)
    emit_lr(sk, 'step_skirt', 'Body', td=0.8, bevel=0.012, bevel_seg=3)
    emit_lr(mirrors(), 'mirror_stay', 'Details', td=0.8)
    for side in (1, -1):
        for hous, face, M, key in mirror_set(side):
            o = emit(hous, f'mirror_{key}_{"L" if side > 0 else "R"}', 'Details', td=1.0, bevel=0.004, sharp=50)
            o.matrix_world = M
            o2 = emit(face, f'mirrorface_{key}_{"L" if side > 0 else "R"}', 'Details', td=0.3, recalc=False, sharp=None)
            o2.matrix_world = M
    emit(under_mirror(), 'under_mirror', 'Details', td=0.8)
    emit(wipers(), 'wipers', 'Details', td=0.8)
    emit_lr(door_handle(), 'door_handle', 'Details', td=1.2)
    base, lens = side_repeater()
    emit_lr(base, 'side_rep_base', 'Details', td=1.0)
    emit_lr(lens, 'side_rep_lens', 'Glass')
    emit(visor_and_roof_bits(), 'visor_roof', 'Details', td=0.8)
    emit_lr(corner_vent(), 'corner_vent', 'Details', td=1.0)
    plate, back = BX.number_plate(0.0, Y(0.0030), 0.50, facing=-1)
    emit(plate, 'plate_front', 'Details', td=1.6, recalc=False, sharp=None)
    emit(box(-0.228, 0.228, Y(0.0025), Y(0.03), 0.386, 0.614, 'steel_dark'), 'plate_front_back', 'Details', td=0.4)
