"""Cab shell of the medium (4 t) cab-over: painted panels (Body), glazing, bumper.

Station s = metres behind the front bumper face, z = height, x = left.  The cab outer surface is one
parametric surface S_cab(a, z): a = perimeter parameter (0 on the centre line, A1 = start of the plan
corner radius, A1 + ARC = start of the flat side); the side itself is S_side(s, z)."""
import math, numpy as np
from lib import *

PI = math.pi
Z_BELT = 1.62          # bottom of the side windows
Z_WS0, Z_WS1 = 1.725, 2.365
Z_EDGE = 2.45          # top of the wall surfaces (start of the roof roll)
Z_ROOF = 2.55
S_BACK = 1.745         # cab back wall
RB = 0.055             # plan radius of the rear corners
RC, CR, A1 = 0.12, 0.025, 0.985
ARC = RC * PI / 2
WHEEL_S, WHEEL_Z = 1.15, 0.41
R_ARCH = 0.600         # body cut-out around the front wheel
Z_DOOR0 = 0.72         # door bottom
Z_CAB0 = 0.80          # bottom edge of the rear quarter / back wall

# front centre-line station as a function of height (spline through (z, s))
_SF = np.array([(0.30, 0.112), (0.90, 0.104), (1.30, 0.100), (1.58, 0.106), (1.70, 0.128), (1.85, 0.170), (2.36, 0.335), (2.45, 0.368), (2.70, 0.46)])
_SFD = spline(_SF, 12)


def sf(z):
    return np.interp(np.asarray(z, dtype=np.float64), _SFD[:, 0], _SFD[:, 1])


def hw(z):
    """Half width of the cab side at height z (tumblehome above the belt)."""
    z = np.asarray(z, dtype=np.float64)
    t = np.clip((z - 1.55) / 0.90, 0.0, 1.3)
    return 1.115 - 0.040 * t ** 1.5


def sc(z):
    return sf(z) + CR + RC


def s_df(z):
    """Front edge of the door (A-pillar line) at height z."""
    return sc(z) + 0.025


def S_cab(a, z):
    a = np.asarray(a, dtype=np.float64); z = np.asarray(z, dtype=np.float64)
    a, z = np.broadcast_arrays(a, z)
    sg = np.where(a < 0, -1.0, 1.0); aa = np.abs(a)
    h = hw(z); xa = h - RC
    th = np.clip((aa - A1) / RC, 0.0, PI / 2)
    x = np.where(aa <= A1, aa / A1 * xa, xa + RC * np.sin(th))
    s = sf(z) + np.where(aa <= A1, CR * (aa / A1) ** 2, CR + RC * (1 - np.cos(th)))
    s = s + np.clip(aa - A1 - ARC, 0.0, None)
    return np.stack([sg * x, Y(s), z], axis=-1)


def a_side(s, z):
    return A1 + ARC + (np.asarray(s) - sc(z))


def S_side(s, z):
    s = np.asarray(s, dtype=np.float64); z = np.asarray(z, dtype=np.float64)
    s, z = np.broadcast_arrays(s, z)
    return np.stack([hw(z), Y(s), z], axis=-1)


def S_back(x, z):
    x = np.asarray(x, dtype=np.float64); z = np.asarray(z, dtype=np.float64); x, z = np.broadcast_arrays(x, z)
    return np.stack([x, np.full(x.shape, Y(S_BACK)), z], axis=-1)


def arch_pts(r, ph0, ph1, n):
    """Points (s, z) on a circle about the front wheel centre; ph measured from the rear horizontal, ccw over the top."""
    out = []
    for ph in np.linspace(ph0, ph1, n):
        out.append((WHEEL_S + r * math.cos(math.radians(ph)), WHEEL_Z + r * math.sin(math.radians(ph))))
    return out


def arch_ph(r, z):
    """Angle on the arch circle where it reaches height z (front half -> >90, rear half -> <90)."""
    return math.degrees(math.asin((z - WHEEL_Z) / r))


# ----------------------------------------------------------------------------- outlines (side view, (s, z))
def door_outline():
    zt = Z_EDGE - 0.035
    pts = []
    zs = np.linspace(Z_DOOR0, zt - 0.05, 12)
    pts += [(float(s_df(z)), float(z)) for z in zs]
    pts += arc2((float(s_df(zt - 0.05)) + 0.045, zt - 0.045), 0.045, 180, 90, 4)[1:]
    pts += arc2((1.300 - 0.04, zt - 0.04), 0.04, 90, 0, 4)
    # rear edge down to the arch, then along the arch to the bottom edge
    ph_r = math.degrees(math.acos((1.300 - WHEEL_S) / (R_ARCH + 0.005)))
    pts += [(1.300, 1.30)]
    ph_b = 180 - arch_ph(R_ARCH + 0.005, Z_DOOR0)
    pts += arch_pts(R_ARCH + 0.005, ph_r, ph_b, 14)
    return np.array(pts)


def window_main():
    zt = 2.335
    pts = [(float(s_df(Z_BELT + 0.01)) + 0.050, Z_BELT + 0.01), (1.245, Z_BELT + 0.01), (1.245, zt), (float(s_df(zt)) + 0.050, zt)]
    return rpoly(pts, [0.03, 0.035, 0.05, 0.06], 4)


def window_safe():
    """Lower safety window in the passenger (left) door."""
    pts = [(0.355, 1.06), (0.640, 1.13), (0.655, 1.53), (0.375, 1.53)]
    return rpoly(pts, [0.06, 0.07, 0.05, 0.05], 4)


def window_rear():
    return np.array(rrect(0.86, 0.36, 0.07, 5, cx=0.0, cy=2.065))


HANDLE = rpoly([(1.170, 1.455), (1.245, 1.455), (1.245, 1.625), (1.170, 1.625)], 0.018, 3)
REP = rpoly([(0.330, 0.790), (0.440, 0.790), (0.440, 0.840), (0.330, 0.840)], 0.012, 3)


def clip_inside(poly_inner, pts):
    return pts[pts_in_poly(pts, poly_inner)]


def build_shell():
    gap = 0.0035
    gu_side = np.arange(0.25, 1.80, 0.10)
    gv_side = np.arange(0.70, Z_EDGE + 0.05, 0.10)
    # ---- doors (left with safety window; right without)
    dpoly = offset_poly(resample_closed(door_outline(), 0.06), -gap)
    wm = window_main(); ws = window_safe()
    for side, holes in (('L', [wm, ws, HANDLE]), ('R', [wm, HANDLE])):
        g = panel(S_side, dpoly, holes, gu_side, gv_side, m='paint', maxseg=0.05, flange=0.018)
        o = emit(g, 'door_' + side, 'Body', td=1.0)
        if side == 'R':
            o.matrix_world = Matrix.Diagonal((-1, 1, 1, 1))
    # ---- rear quarter: from the door shut line to the rear corner, above the arch
    zt = Z_EDGE - 0.035
    ph_r = math.degrees(math.acos((1.300 - WHEEL_S) / (R_ARCH + 0.005)))
    ph_e = arch_ph(R_ARCH + 0.005, Z_CAB0)
    q = [(1.300, zt), (S_BACK - RB, zt), (S_BACK - RB, Z_CAB0)]
    q += arch_pts(R_ARCH + 0.005, ph_e, ph_r, 8)
    q += [(1.300, 1.30)]
    qpoly = offset_poly(resample_closed(np.array(q), 0.06), -gap)
    g = panel(S_side, qpoly, [], gu_side, gv_side, m='paint', maxseg=0.05, flange=0.018)
    emit_lr(g, 'quarter', 'Body')
    # ---- rear corner (vertical radius) and back wall with window
    zs = np.concatenate([np.arange(Z_CAB0, Z_EDGE - 0.035, 0.12), [Z_EDGE - 0.035]])

    def S_rc(t, z):
        t = np.asarray(t, dtype=np.float64); z = np.asarray(z, dtype=np.float64); t, z = np.broadcast_arrays(t, z)
        x = hw(z) - RB + RB * np.cos(t)
        s = S_BACK - RB + RB * np.sin(t)
        return np.stack([x, Y(s), z], axis=-1)
    g = grid(S_rc, np.linspace(0, PI / 2, 6), zs, m='paint')
    emit_lr(g, 'rear_corner', 'Body')

    def S_bw(u, z):
        u = np.asarray(u, dtype=np.float64); z = np.asarray(z, dtype=np.float64); u, z = np.broadcast_arrays(u, z)
        return np.stack([u * (hw(z) - RB), np.full(u.shape, Y(S_BACK)), z], axis=-1)
    wr = window_rear()
    lim = float(hw(2.2) - RB)
    bw = np.array([(-1, Z_CAB0), (1, Z_CAB0), (1, Z_EDGE - 0.035), (-1, Z_EDGE - 0.035)])
    holes = [np.column_stack([wr[:, 0] / lim, wr[:, 1]])]
    g = panel(S_bw, resample_closed(bw, 0.1), holes, np.linspace(-0.95, 0.95, 11), np.arange(0.9, 2.4, 0.12), m='paint', flip=True,
              flange=0.0, maxseg=0.08)
    emit(g, 'back_wall', 'Body', td=0.6)
    # ---- front lid (upper centre) and corner panels with the headlamp openings
    lid = rpoly([(-0.603, 1.288), (0.603, 1.288), (0.603, 1.655), (-0.603, 1.655)], [0.02, 0.02, 0.01, 0.01], 3)
    g = panel(S_cab, offset_poly(lid, -gap), [], np.arange(-0.55, 0.56, 0.11), np.arange(1.33, 1.64, 0.08), m='paint', maxseg=0.06, flange=0.02)
    emit(g, 'front_lid', 'Body')
    zz = np.linspace(0.905, 1.655, 9)
    cp = [(0.607, 0.905)] + [(float(a_side(s_df(z) - 0.0, z)), float(z)) for z in zz] + [(0.607, 1.655)]
    cpoly = offset_poly(resample_closed(np.array(cp), 0.05), -gap)
    gu = np.concatenate([[0.62, 0.75, 0.88], A1 + np.linspace(0, ARC, 7), [A1 + ARC + 0.01]])
    g = panel(S_cab, cpoly, [LAMP_HOLE], gu, np.arange(0.95, 1.65, 0.07), m='paint', maxseg=0.04, flange=0.022)
    emit_lr(g, 'corner_panel', 'Body')
    # ---- windscreen surround (A pillars, header) down to the lid
    zz = np.linspace(1.660, Z_EDGE, 16)
    right = [(float(a_side(s_df(z) - gap, z)), float(z)) for z in zz]
    sur = right + [(-a, z) for a, z in right[::-1]]
    wsp = ws_poly()
    gu = np.concatenate([np.arange(-0.9, 0.91, 0.15), A1 + np.linspace(0, ARC, 6), -(A1 + np.linspace(0, ARC, 6))])
    g = panel(S_cab, np.array(sur), [wsp], gu, np.arange(1.70, Z_EDGE, 0.09), m='paint', maxseg=0.05, flange=0.012)
    emit(g, 'screen_surround', 'Body')
    # glass, frit and seal
    g = panel(S_cab, offset_poly(wsp, 0.004), [], np.arange(-0.9, 0.91, 0.15), np.arange(1.80, Z_WS1, 0.12), m='M_glass_clear', maxseg=0.06,
              flange=0, offset=-0.006)
    emit(g, 'windscreen', 'Glass')
    g = panel(S_cab, offset_poly(wsp, 0.010), [offset_poly(wsp, -0.050)], None, None, m='black_gloss', maxseg=0.06, flange=0, offset=-0.009)
    emit(g, 'windscreen_frit', 'Details', td=0.6)
    seal = panel(S_cab, offset_poly(wsp, 0.003), [offset_poly(wsp, -0.008)], None, None, m='rubber', maxseg=0.06, flange=0, offset=-0.003)
    emit(seal, 'windscreen_seal', 'Details', td=0.6)
    # ---- black arch trim on the side around the front wheel
    tr = arch_pts(R_ARCH + 0.055, 180 - arch_ph(R_ARCH + 0.055, Z_DOOR0 - 0.30), arch_ph(R_ARCH + 0.055, Z_CAB0 - 0.15), 22)
    tr += arch_pts(R_ARCH - 0.012, arch_ph(R_ARCH - 0.012, Z_CAB0 - 0.15), 180 - arch_ph(R_ARCH - 0.012, Z_DOOR0 - 0.30), 22)
    g = panel(S_side, np.array(tr), [], None, None, m='black_plastic', maxseg=0.05, flange=0.035, offset=0.004, fillet=0.006)
    emit_lr(g, 'arch_trim', 'Details', td=0.8)


def ws_poly():
    aw = 0.972
    return rpoly([(-aw, Z_WS0), (aw, Z_WS0), (aw, Z_WS1), (-aw, Z_WS1)], [0.06, 0.06, 0.09, 0.09], 5)


# headlamp opening in the corner panel (a, z)
LAMP_HOLE = rpoly([(0.640, 0.938), (A1 + 0.075, 0.938), (A1 + 0.075, 1.262), (0.640, 1.262)], [0.025, 0.03, 0.03, 0.025], 4)


def build_glass_side():
    wm = window_main(); ws = window_safe(); wr = window_rear()
    for nm, w, fr in (('main', wm, 0.028), ('safe', ws, 0.030)):
        inner = offset_poly(w, -fr)
        frame = panel(S_side, w, [inner], None, None, m='black_satin', maxseg=0.05, flange=0.014, offset=-0.002, fillet=0.002)
        glass = panel(S_side, offset_poly(inner, 0.004), [], np.arange(0.4, 1.3, 0.2), np.arange(1.1, 2.35, 0.2), m='M_glass_window',
                      maxseg=0.08, flange=0, offset=-0.013)
        if nm == 'main':
            emit_lr(frame, 'winframe_main', 'Details', td=0.7)
            emit_lr(glass, 'glass_door', 'Glass')
        else:
            emit(frame, 'winframe_safe', 'Details', td=0.7)
            emit(glass, 'glass_safe', 'Glass')
    # rear window: rubber gasket and glass in the back wall
    yb = Y(S_BACK)
    gas = prism(offset_poly(wr, 0.018), yb - 0.02, yb + 0.010, 'rubber', holes=[offset_poly(wr, -0.012)], plane='xz')
    emit(gas, 'rear_window_seal', 'Details', td=0.6, bevel=0.004)
    gl = prism(offset_poly(wr, -0.008), yb + 0.002, yb + 0.004, 'M_glass_window', plane='xz')
    emit(gl, 'glass_rear', 'Glass')


# bumper: plan half width, corner radius, crown; vertical profile (v=z on the face, depth, z)
HW_B, RC_B, CR_B = 1.100, 0.17, 0.030
A1B = HW_B - RC_B
ARC_B = RC_B * PI / 2
SC_B = CR_B + RC_B
B_PROF = np.array([(0.380, 0.090, 0.388), (0.400, 0.045, 0.392), (0.420, 0.018, 0.405), (0.440, 0.005, 0.425), (0.465, 0.0, 0.465),
                   (0.840, 0.0, 0.840), (0.858, 0.004, 0.860), (0.872, 0.016, 0.876), (0.885, 0.040, 0.889), (0.900, 0.090, 0.897)])


def S_bump(a, v):
    a = np.asarray(a, dtype=np.float64); v = np.asarray(v, dtype=np.float64) + 0 * a
    d = np.interp(v, B_PROF[:, 0], B_PROF[:, 1]); z = np.interp(v, B_PROF[:, 0], B_PROF[:, 2])
    sg = np.where(a < 0, -1.0, 1.0); aa = np.abs(a)
    th = np.clip((aa - A1B) / RC_B, 0.0, PI / 2)
    rc = RC_B - d
    x = np.where(aa <= A1B, aa, A1B + rc * np.sin(th))
    s = np.where(aa <= A1B, CR_B * (aa / A1B) ** 2 + d, CR_B + RC_B - rc * np.cos(th))
    s = s + np.clip(aa - A1B - ARC_B, 0.0, None)
    x = np.where(aa > A1B + ARC_B, HW_B - d, x)
    return np.stack([sg * x, Y(s), z], axis=-1)


def a_bump_side(s):
    return A1B + ARC_B + (s - SC_B)


INTAKE = rpoly([(-0.600, 0.475), (0.600, 0.475), (0.640, 0.650), (-0.640, 0.650)], [0.03, 0.03, 0.03, 0.03], 3)
FOG = rpoly([(0.745, 0.505), (0.945, 0.505), (0.945, 0.600), (0.745, 0.600)], 0.025, 3)
SLOT = rpoly([(-0.42, 0.760), (0.42, 0.760), (0.42, 0.795), (-0.42, 0.795)], 0.015, 3)


def build_bumper():
    a_end = a_bump_side(0.262)
    outl = resample_closed(np.array([(-a_end, 0.380), (a_end, 0.380), (a_end, 0.900), (-a_end, 0.900)]), 0.05)
    gu = np.concatenate([np.arange(-0.85, 0.86, 0.12), A1B + np.linspace(0, ARC_B, 9), -(A1B + np.linspace(0, ARC_B, 9))])
    gv = np.concatenate([B_PROF[:5, 0] + 1e-4, [0.52, 0.58, 0.64, 0.70, 0.76, 0.80], B_PROF[5:, 0] - 1e-4])
    fog_r = FOG * np.array([-1, 1])
    g = panel(S_bump, outl, [INTAKE, FOG, fog_r, SLOT], gu, gv, m='paint', flange=0.035, fillet=0.004, snap_v=list(gv))
    emit(g, 'bumper', 'Body', td=1.0)


def build_roof():
    """Roof: a rolled edge from the top of the walls into a flat, slightly crowned roof panel."""
    z0 = Z_EDGE
    # plan contour at z0: front + sides from S_cab, rear corners + back wall
    a_end = float(a_side(S_BACK - RB, z0))
    aa = np.concatenate([np.linspace(0, A1, 12)[:-1], A1 + np.linspace(0, ARC, 7)[:-1], np.linspace(A1 + ARC, a_end, 12)])
    half = S_cab(aa, np.full(len(aa), z0))
    h0 = float(hw(z0))
    rc = [(h0 - RB + RB * math.cos(t), Y(S_BACK - RB + RB * math.sin(t)), z0) for t in np.linspace(0, PI / 2, 6)[1:]]
    back = [(x, Y(S_BACK), z0) for x in np.linspace(h0 - RB, 0, 8)[1:]]
    halfp = np.vstack([half, rc, back])
    # up-tangents of the wall surface along the contour
    eps = 1e-3
    up = np.vstack([(S_cab(aa, np.full(len(aa), z0 + eps)) - S_cab(aa, np.full(len(aa), z0 - eps))),
                    np.tile([float(hw(z0 + eps) - hw(z0 - eps)), 0.0, 2 * eps], (len(rc), 1)),
                    np.tile([0.0, 0.0, 2 * eps], (len(back), 1))])
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    left = np.vstack([halfp[::-1][:-1] * np.array([-1, 1, 1]), halfp])     # full contour from back centre around the front to back centre
    upf = np.vstack([up[::-1][:-1] * np.array([-1, 1, 1]), up])
    n = len(left)
    # inward horizontal direction = towards the plan centroid
    cen = np.array([0.0, Y(0.95), z0])
    zr = Z_ROOF
    rows = []
    T = np.linspace(0, 1, 7)
    inner = []
    for i in range(n):
        p0 = left[i]; t = upf[i]
        k = (zr - 0.008 - p0[2]) / max(t[2], 0.2)
        p1 = p0 + t * k
        d = cen - p1; d[2] = 0; d /= np.linalg.norm(d)
        p2 = p1 + d * 0.11
        p2[2] = zr - 0.006
        row = [(1 - s) ** 2 * p0 + 2 * (1 - s) * s * p1 + s * s * p2 for s in T]
        rows.append(row); inner.append(p2)
    v = np.array([p for row in rows for p in row])
    m = len(T)
    f = []
    for i in range(n - 1):
        for j in range(m - 1):
            f.append((i * m + j, (i + 1) * m + j, (i + 1) * m + j + 1, i * m + j + 1))
    roll = Geo(v, f, ['paint'] * len(f))
    orient_from(roll, lambda c: np.array([0.0, Y(0.95), Z_EDGE - 0.6]))
    emit(roll, 'roof_roll', 'Body', td=0.7, sharp=70, recalc=False)
    # roof panel with a slight crown
    inner = np.array(inner)
    poly2 = inner[:, :2]
    pv, tris = cdt(poly2, [], np.array([(x, y) for x in np.arange(-1.0, 1.01, 0.2) for y in np.arange(Y(0.5), Y(1.75), 0.2)]))
    zc = zr - 0.006 + 0.006 * (1 - (pv[:, 0] / 1.05) ** 2).clip(0, 1)
    vv = np.column_stack([pv, zc])
    g = Geo(vv, [tuple(int(i) for i in t) for t in tris], ['paint'] * len(tris))
    orient_from(g, np.array([0.0, Y(0.95), 0.0]))
    emit(g, 'roof_panel', 'Body', td=0.5, recalc=False)


def build():
    build_shell()
    build_glass_side()
    build_bumper()
    build_roof()
