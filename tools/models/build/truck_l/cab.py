"""Cab shell: painted panels (Body), glazing, bumper, roof deflector."""
import math, numpy as np
from lib import *

PI = math.pi
# ----------------------------------------------------------------------------- surface definitions
HW_LOW, RC_LOW, SF_LOW, CR_LOW = 1.238, 0.13, 0.035, 0.022
A1L = HW_LOW - RC_LOW
ARC_L = RC_LOW * PI / 2
SC_LOW = SF_LOW + CR_LOW + RC_LOW          # station where the lower cab side starts
Z_COWL = 2.000                              # top of the lower cab (front lid top)
Z_GH0 = 2.030                               # bottom of the greenhouse
Z_TOP = 2.900                               # top of the cab wall
S_REAR = 2.000                              # cab back wall station
RC_UP, CR_UP, A1U = 0.055, 0.022, 1.10
ARC_U = RC_UP * PI / 2
HW_DOOR = 1.210
WHEEL_S, WHEEL_Z = 1.40, 0.50


def hw(z):
    """Half width of the cab side (door surface) at height z, without the wheel-arch flare."""
    z = np.asarray(z, dtype=np.float64)
    t = np.clip((z - 2.0) / 0.9, 0.0, 1.5)
    return HW_DOOR - 0.100 * t ** 1.25


def sf_up(z):
    return 0.130 + 0.335 * (np.asarray(z, dtype=np.float64) - 2.03)


def sc_up(z):
    return sf_up(z) + CR_UP + RC_UP


def s_doorfront(z):
    """Front edge of the door above the belt line (A-pillar line)."""
    return 0.335 + 0.185 * (np.asarray(z, dtype=np.float64) - 2.02)


def S_low(a, z):
    a = np.asarray(a, dtype=np.float64); z = np.asarray(z, dtype=np.float64) + 0 * a
    sg = np.where(a < 0, -1.0, 1.0); aa = np.abs(a)
    th = np.clip((aa - A1L) / RC_LOW, 0.0, PI / 2)
    x = np.where(aa <= A1L, aa, A1L + RC_LOW * np.sin(th))
    s = np.where(aa <= A1L, SF_LOW + CR_LOW * (aa / A1L) ** 2, SF_LOW + CR_LOW + RC_LOW * (1 - np.cos(th)))
    s = s + np.clip(aa - A1L - ARC_L, 0.0, None)
    return np.stack([sg * x, Y(s), z], axis=-1)


def a_low_side(s):
    return A1L + ARC_L + (s - SC_LOW)


def S_up(a, z):
    a = np.asarray(a, dtype=np.float64); z = np.asarray(z, dtype=np.float64) + 0 * a
    sg = np.where(a < 0, -1.0, 1.0); aa = np.abs(a)
    h = hw(z); xa = h - RC_UP
    th = np.clip((aa - A1U) / RC_UP, 0.0, PI / 2)
    x = np.where(aa <= A1U, aa / A1U * xa, xa + RC_UP * np.sin(th))
    s = sf_up(z) + np.where(aa <= A1U, CR_UP * (aa / A1U) ** 2, CR_UP + RC_UP * (1 - np.cos(th)))
    s = s + np.clip(aa - A1U - ARC_U, 0.0, None)
    return np.stack([sg * x, Y(s), z], axis=-1)


def a_up_side(s, z):
    return A1U + ARC_U + (s - sc_up(z))


# wheel-arch flare crease (side view: station, height)
CREASE = np.array([(-0.60, 0.42), (0.00, 0.86), (0.24, 1.02), (0.45, 1.19), (0.70, 1.37), (0.90, 1.52), (1.08, 1.635),
                   (1.25, 1.70), (1.43, 1.715), (2.00, 1.715), (2.80, 1.715)])
CREASE_D = spline(CREASE, 6)
FLARE = 0.032
FLARE_W = 0.075


def crease_dist(s, z):
    """Signed distance to the crease (positive below it = flared zone)."""
    p = np.stack([np.asarray(s, dtype=np.float64).ravel(), np.asarray(z, dtype=np.float64).ravel()], axis=1)
    a = CREASE_D[:-1]; b = CREASE_D[1:]
    ab = b - a
    t = np.clip(((p[:, None, :] - a[None]) * ab[None]).sum(-1) / (ab * ab).sum(-1)[None], 0, 1)
    q = a[None] + t[..., None] * ab[None]
    d = np.linalg.norm(p[:, None, :] - q, axis=-1)
    i = np.argmin(d, axis=1)
    dm = d[np.arange(len(p)), i]
    cr = ab[i, 0] * (p[:, 1] - a[i, 1]) - ab[i, 1] * (p[:, 0] - a[i, 0])
    return np.where(cr < 0, dm, -dm).reshape(np.shape(s))


def flare(s, z):
    d = np.clip(crease_dist(s, z) / FLARE_W, 0.0, 1.0)
    return FLARE * d * d * d * (d * (d * 6 - 15) + 10)


def S_side(s, z):
    s = np.asarray(s, dtype=np.float64); z = np.asarray(z, dtype=np.float64)
    s, z = np.broadcast_arrays(s, z)
    x = hw(z) + flare(s, z)
    return np.stack([x, Y(s), z], axis=-1)


# bumper
HW_B, RC_B, CR_B = 1.245, 0.17, 0.035
A1B = HW_B - RC_B
ARC_B = RC_B * PI / 2
SC_B = CR_B + RC_B
# vertical profile: v == z on the wall; (v, depth, z)
B_PROF = np.array([(0.235, 0.085, 0.292), (0.275, 0.045, 0.292), (0.300, 0.020, 0.297), (0.318, 0.006, 0.308), (0.335, 0.0, 0.325),
                   (0.38, -0.004, 0.38), (0.44, 0.0, 0.44),
                   (1.135, 0.0, 1.135), (1.150, 0.003, 1.150), (1.162, 0.011, 1.160), (1.172, 0.022, 1.165), (1.20, 0.050, 1.166)])
B_PROF[:, 1] += 0.004     # the slight bulge below the wall is the foremost point of the truck (station 0)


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


# deflector (roof fairing)
D_S0, D_S1 = 0.455, 2.03
D_ZB = Z_TOP + 0.012
D_TOP = np.array([(0.455, 2.955), (0.50, 3.07), (0.58, 3.19), (0.72, 3.335), (0.94, 3.50), (1.30, 3.63), (1.69, 3.705), (1.91, 3.724), (2.03, 3.726)])
D_TOPD = spline(D_TOP, 10)


def d_top(s):
    return np.interp(s, D_TOPD[:, 0], D_TOPD[:, 1])


def d_w(s):
    sig = np.clip((np.asarray(s) - D_S0) / 0.42, 1e-4, 1.0)
    n = 2.6
    return (1.075 + 0.035 * np.clip((s - 0.6) / 1.0, 0, 1)) * (1 - (1 - sig) ** n) ** (1 / n)


def S_defl(s, ph):
    """ph 0 = base at the side, pi/2 = crown on the centre line (left half)."""
    s = np.asarray(s, dtype=np.float64); ph = np.asarray(ph, dtype=np.float64)
    s, ph = np.broadcast_arrays(s, ph)
    w = d_w(s); h = d_top(s) - D_ZB
    n = 6.5
    c = np.clip(np.cos(ph), 0, 1); sn = np.clip(np.sin(ph), 0, 1)
    x = w * c ** (2 / n)
    z = D_ZB + h * sn ** (2 / n)
    # sculpted scoop on the side wall
    band = np.clip((ph - 0.10) / 0.22, 0, 1) * np.clip((0.86 - ph) / 0.26, 0, 1)
    band = band * band * (3 - 2 * band)
    ramp = np.clip((s - 0.78) / 0.45, 0, 1); ramp = ramp * ramp * (3 - 2 * ramp)
    x = x - 0.045 * band * ramp
    return np.stack([x, Y(s), z], axis=-1)


# ----------------------------------------------------------------------------- outlines (side view)
def door_outline():
    """Door outline in (station, height)."""
    pts = [(0.240, 0.800), (0.240, 1.985)]
    pts += [(0.262, 2.018), (0.335, 2.030)]
    zt = Z_TOP - 0.02
    pts += [(float(s_doorfront(zt - 0.08)), zt - 0.08)]
    pts += arc2((float(s_doorfront(zt - 0.06)) + 0.060, zt - 0.06), 0.060, 180, 90, 5)[1:]
    pts += arc2((1.375, zt - 0.055), 0.055, 90, 0, 5)
    pts += [(1.430, 1.72)]
    # S curve following the wheel arch flare
    for (s, z) in ((1.426, 1.62), (1.40, 1.50), (1.335, 1.40), (1.24, 1.315)):
        pts.append((s, z))
    for ph in (67, 60, 52, 44, 36, 29, 22):
        r = 0.80
        pts.append((WHEEL_S - r * math.cos(math.radians(ph)), WHEEL_Z + r * math.sin(math.radians(ph))))
    return np.array(pts)


WIN_MAIN = None
WIN_SAFE = None


def window_main():
    """Door window opening (outer edge of the black frame)."""
    zt = Z_TOP - 0.065
    pts = [(float(s_doorfront(2.045)) + 0.022, 2.045), (1.385, 2.215), (1.385, zt), (float(s_doorfront(zt)) + 0.022, zt)]
    return rpoly(pts, [0.03, 0.06, 0.05, 0.05], 4)


def window_safe():
    pts = [(0.325, 1.455), (0.790, 1.560), (0.770, 1.895), (0.325, 1.745)]
    return rpoly(pts, [0.05, 0.07, 0.07, 0.05], 4)


def build_shell():
    gap = 0.0035
    gu_side = np.arange(0.20, 2.05, 0.11)
    gv_side = np.arange(0.75, Z_TOP + 0.05, 0.11)
    crease_lines = []
    for off in (0.0, 0.25, 0.5, 0.75, 1.0):
        ln = CREASE_D.copy()
        t = np.gradient(ln, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True)
        nrm = np.stack([t[:, 1], -t[:, 0]], axis=1)
        crease_lines.append(resample_open(ln + nrm * (off * FLARE_W), 0.06))

    def clip_lines(lines, poly, margin=0.012):
        """Keep the parts of polylines that lie inside poly (shrunk by margin)."""
        inner = offset_poly(poly, -margin)
        out = []
        for ln in lines:
            ins = pts_in_poly(ln, inner)
            cur = []
            for p, ok in zip(ln, ins):
                if ok:
                    cur.append(p)
                else:
                    if len(cur) > 1:
                        out.append(np.array(cur))
                    cur = []
            if len(cur) > 1:
                out.append(np.array(cur))
        return out

    # ---- doors
    dout = resample_closed(door_outline(), 0.07)
    dpoly = offset_poly(dout, -gap)
    wm = window_main(); ws = window_safe()
    handle_hole = rpoly([(1.165, 1.660), (1.285, 1.660), (1.285, 1.930), (1.165, 1.930)], 0.02, 3)
    for side, holes in (('L', [wm, ws, handle_hole]), ('R', [wm, handle_hole])):
        g = panel(S_side, dpoly, holes, gu_side, gv_side, m='paint', extra_lines=clip_lines(crease_lines, dpoly), maxseg=0.06,
                  flange=0.016)
        o = emit(g, 'door_' + side, 'Body', td=1.0)
        if side == 'R':
            o.matrix_world = Matrix.Diagonal((-1, 1, 1, 1))
    # ---- quarter panel (behind the door, with the fender band over the wheel arch)
    q = [(1.430, Z_TOP - 0.02)]
    q += [(1.97, Z_TOP - 0.02), (1.97, 1.268), (WHEEL_S, 1.268)]
    for ph in (82, 74, 66, 58, 50, 42, 34, 27, 22.5):
        r = 0.768
        q.append((WHEEL_S - r * math.cos(math.radians(ph)), WHEEL_Z + r * math.sin(math.radians(ph))))
    # back up along the door S-curve (reverse of the door outline tail)
    dd = door_outline()
    tail = dd[-12:][::-1]          # from (bottom of S) up to (1.43, 1.72)
    q += [tuple(p) for p in tail]
    q = np.array(q)
    qpoly = offset_poly(resample_closed(q, 0.07), -gap)
    g = panel(S_side, qpoly, [], gu_side, gv_side, m='paint', extra_lines=clip_lines(crease_lines, qpoly), maxseg=0.06, flange=0.016)
    emit_lr(g, 'quarter', 'Body')
    # ---- rear corner + back wall
    def S_rearcorner(t, z):
        t = np.asarray(t, dtype=np.float64); z = np.asarray(z, dtype=np.float64); t, z = np.broadcast_arrays(t, z)
        r = 0.035
        x = hw(z) + flare(1.97 + 0 * z, z) - r + r * np.cos(t)
        s = 1.97 + r * np.sin(t)
        return np.stack([x, Y(s), z], axis=-1)
    zs = np.concatenate([np.arange(1.268, 2.0, 0.09), np.arange(2.0, Z_TOP - 0.02, 0.13), [Z_TOP - 0.02]])
    g = grid(S_rearcorner, np.linspace(0, PI / 2, 5), zs, m='paint')
    emit_lr(g, 'rear_corner', 'Body')

    def S_back(x, z):
        x = np.asarray(x, dtype=np.float64); z = np.asarray(z, dtype=np.float64); x, z = np.broadcast_arrays(x, z)
        lim = hw(z) + flare(1.97 + 0 * z, z) - 0.035
        return np.stack([np.clip(x, -1, 1) * lim, np.full(x.shape, Y(2.005)), z], axis=-1)
    g = grid(S_back, np.linspace(-1, 1, 9), zs, m='paint', flip=True)
    emit(g, 'back_wall', 'Body', td=0.5)
    # ---- front lid (with the hexagonal grille opening cut into its lower edge)
    hexp = [(-0.985, 1.186), (-0.764, 1.186), (-0.838, 1.405), (-0.640, 1.700), (0.640, 1.700), (0.838, 1.405), (0.764, 1.186), (0.985, 1.186),
            (0.985, 1.992), (-0.985, 1.992)]
    lid = rpoly(hexp, [0.02, 0.02, 0.05, 0.05, 0.05, 0.05, 0.02, 0.02, 0.03, 0.03], 4)
    lid = offset_poly(lid, -gap)
    g = panel(S_low, lid, [], np.arange(-0.9, 0.91, 0.18), np.arange(1.2, 1.99, 0.16), m='paint', maxseg=0.08, flange=0.02)
    emit(g, 'front_lid', 'Body')
    # ---- corner panels
    a_end = a_low_side(0.240)
    cp = [(0.985, 1.186), (a_end, 1.186), (a_end, 1.992), (0.985, 1.992)]
    cpoly = offset_poly(rpoly(cp, [0.012, 0.012, 0.02, 0.02], 3), -gap)
    vent = rpoly([(1.035, 1.250), (1.090, 1.250), (1.090, 1.345), (1.035, 1.345)], 0.012, 3)
    gu = np.concatenate([[1.04], A1L + np.linspace(0, ARC_L, 9), [a_end - 0.03]])
    g = panel(S_low, cpoly, [vent], gu, np.arange(1.25, 1.99, 0.18), m='paint', maxseg=0.05, flange=0.02)
    emit_lr(g, 'corner_panel', 'Body')
    # ---- windscreen surround (A pillars + header + lower rail)
    def a_edge(z):
        return a_up_side(s_doorfront(z) - gap, z)
    zz = np.linspace(Z_GH0, Z_TOP, 15)
    right = [(float(a_edge(z)), float(z)) for z in zz]
    left = [(-a, z) for a, z in right[::-1]]
    sur = right + left
    ws_poly = rpoly([(-1.066, 2.072), (1.066, 2.072), (1.066, Z_TOP - 0.05), (-1.066, Z_TOP - 0.05)], 0.075, 5)
    gu = np.concatenate([np.arange(-1.0, 1.01, 0.2), A1U + np.linspace(0, ARC_U, 6), -(A1U + np.linspace(0, ARC_U, 6))])
    g = panel(S_up, np.array(sur), [ws_poly], gu, np.arange(2.05, Z_TOP, 0.1), m='paint', maxseg=0.07, flange=0.012)
    emit(g, 'screen_surround', 'Body')
    # windscreen glass + black frit band behind it
    g = panel(S_up, offset_poly(ws_poly, 0.004), [], np.arange(-1.0, 1.01, 0.2), np.arange(2.15, Z_TOP - 0.1, 0.18), m='M_glass_clear', maxseg=0.07,
              flange=0, offset=-0.005)
    emit(g, 'windscreen', 'Glass')
    frit_in = offset_poly(ws_poly, -0.045)
    g = panel(S_up, offset_poly(ws_poly, 0.012), [frit_in], None, None, m='black_gloss', maxseg=0.07, flange=0, offset=-0.008)
    emit(g, 'windscreen_frit', 'Details', td=0.6)
    # rubber seal around the windscreen
    seal = panel(S_up, offset_poly(ws_poly, 0.004), [offset_poly(ws_poly, -0.010)], None, None, m='rubber', maxseg=0.07, flange=0, offset=-0.002)
    emit(seal, 'windscreen_seal', 'Details', td=0.6)
    # ---- cowl ledge between lower cab top and greenhouse bottom (black in the middle, paint at the corners)
    aL_end = a_low_side(0.240)
    def cowl(u, w):   # u in [-1,1] fraction along perimeter, w 0..1 from lower cab edge to the greenhouse foot
        u = np.asarray(u, dtype=np.float64); w = np.asarray(w, dtype=np.float64); u, w = np.broadcast_arrays(u, w)
        p0 = S_low(u * aL_end, np.full(u.shape, Z_COWL - 0.004))
        aU = u * float(a_up_side(0.335 - gap, Z_GH0))
        p1 = S_up(aU, np.full(u.shape, Z_GH0))
        ww = w[..., None]
        p = p0 * (1 - ww) + p1 * ww
        p[..., 2] += 0.010 * np.sin(np.clip(w, 0, 1) * PI) * (np.abs(u) < 0.79)
        return p
    ufr = 0.985 / aL_end
    us_mid = np.linspace(-ufr, ufr, 21)
    g = grid(cowl, us_mid, np.linspace(0, 1, 5), m='black_plastic', flip=True)
    emit(g, 'cowl_panel', 'Details', td=0.8)
    us_c = np.concatenate([np.linspace(ufr, 1.0, 14)])
    g = grid(cowl, us_c, np.linspace(0, 1, 4), m='paint', flip=True)
    emit_lr(g, 'cowl_corner', 'Body')
    # ---- wheel arch trim (black) on the side surface, slightly proud
    tr = []
    for ph in np.linspace(22, 90, 15):
        tr.append((WHEEL_S - 0.762 * math.cos(math.radians(ph)), WHEEL_Z + 0.762 * math.sin(math.radians(ph))))
    tr += [(1.97, 1.262), (1.97, 1.135)]
    for ph in np.linspace(90, 22, 15):
        tr.append((WHEEL_S - 0.635 * math.cos(math.radians(ph)), WHEEL_Z + 0.635 * math.sin(math.radians(ph))))
    g = panel(S_side, np.array(tr), [], None, None, m='black_plastic', maxseg=0.06, flange=0.03, offset=0.003, fillet=0.006)
    emit_lr(g, 'arch_trim', 'Details', td=0.8)


def build_glass_side():
    wm = window_main(); ws = window_safe()
    # door glass (tinted), black window frame (run channel) and inner frit
    for nm, w, fr in (('main', wm, 0.030), ('safe', ws, 0.034)):
        inner = offset_poly(w, -fr)
        frame = panel(S_side, w, [inner], None, None, m='black_satin', maxseg=0.06, flange=0.012, offset=-0.002, fillet=0.002)
        glass = panel(S_side, offset_poly(inner, 0.003), [], np.arange(0.4, 1.4, 0.25), np.arange(2.1, Z_TOP - 0.05, 0.2), m='M_glass_window',
                      maxseg=0.08, flange=0, offset=-0.012)
        if nm == 'main':
            emit_lr(frame, 'winframe_main', 'Details', td=0.7)
            emit_lr(glass, 'glass_door', 'Glass')
        else:
            emit(frame, 'winframe_safe', 'Details', td=0.7)
            emit(glass, 'glass_safe', 'Glass')


def build_bumper():
    gap = 0.003
    a_end = a_bump_side(0.225)
    # ---- corner pieces (paint)
    lamp = rpoly([(0.842, 0.452), (1.168, 0.452), (1.168, 0.935), (0.842, 0.935)], 0.035, 4)
    cp = [(0.745, 0.240), (a_end, 0.240), (a_end, 1.196), (0.745, 1.196)]
    cpoly = np.array(cp)
    cpoly = resample_closed(cpoly, 0.05)
    gu = np.concatenate([[0.8], A1B + np.linspace(0, ARC_B, 10), [a_end - 0.03]])
    gv = np.concatenate([B_PROF[:5, 0] + 1e-4, [0.38, 0.44, 0.6, 0.8, 1.0], B_PROF[7:, 0] - 1e-4])
    g = panel(S_bump, cpoly, [lamp], gu, gv, m='paint', flange=0.03, fillet=0.004, snap_v=list(gv), snap_u=list(gu))
    emit_lr(g, 'bumper_corner', 'Body')
    # ---- centre piece (steel look) with intake and slots
    cen = np.array([(-0.741, 0.240), (0.741, 0.240), (0.741, 1.196), (-0.741, 1.196)])
    cen = resample_closed(cen, 0.06)
    intake = rpoly([(-0.560, 0.660), (0.560, 0.660), (0.640, 0.800), (0.690, 1.060), (-0.690, 1.060), (-0.640, 0.800)],
                   [0.03, 0.03, 0.02, 0.03, 0.03, 0.02], 3)
    slot = rpoly([(0.285, 0.465), (0.585, 0.465), (0.600, 0.560), (0.270, 0.560)], 0.018, 3)
    slot2 = slot * np.array([-1, 1])
    gv2 = np.concatenate([B_PROF[:5, 0] + 1e-4, [0.38, 0.44, 0.6], B_PROF[7:, 0] - 1e-4])
    plate = np.array([(-0.232, 0.382), (0.232, 0.382), (0.232, 0.618), (-0.232, 0.618)])
    g = panel(S_bump, cen, [intake, slot, slot2, plate], np.arange(-0.7, 0.71, 0.14), gv2, m='silver_paint', flange=0.03, fillet=0.004, snap_v=list(gv2))
    emit(g, 'bumper_centre', 'Details', td=1.0)


def build_deflector():
    ss = np.concatenate([D_S0 + 0.42 * np.linspace(0.0005, 1, 16) ** 1.7, np.linspace(0.95, D_S1, 12)[1:]])
    phs = np.concatenate([np.linspace(0, 0.9, 10), np.linspace(0.9, PI / 2, 9)[1:]])
    # symmetric full surface: mirror ph beyond pi/2
    def S_full(s, ph):
        s = np.asarray(s, dtype=np.float64); ph = np.asarray(ph, dtype=np.float64)
        s, ph = np.broadcast_arrays(s, ph)
        right = ph > PI / 2
        p = S_defl(s, np.where(right, PI - ph, ph))
        p = p.copy(); p[..., 0] = np.where(right, -p[..., 0], p[..., 0])
        return p
    phf = np.concatenate([phs, (PI - phs[::-1])[1:]])
    g = grid(S_full, ss, phf, m='paint', flip=False)
    # check orientation: normal should point up at the crown
    emit(g, 'deflector', 'Body', td=0.9)
    # rear closing wall
    rear = S_full(np.full(len(phf), D_S1), phf)
    poly = np.column_stack([rear[:, 0], rear[:, 2]])
    g = prism(poly, Y(D_S1) - 0.004, Y(D_S1), m='paint', plane='xz')
    emit(g, 'deflector_rear', 'Body', td=0.4, recalc=True)
    # skirt strip from the deflector base down to the cab roof edge (black seal)
    # side ears (air deflector side plates at the rear corners)
    e0 = Z_TOP
    ear = spline([(1.60, e0), (1.85, e0), (2.10, e0), (2.10, e0 - 0.32), (2.085, e0 - 0.44), (2.03, e0 - 0.50), (1.96, e0 - 0.46), (1.86, e0 - 0.30), (1.73, e0 - 0.13)], 4, closed=True)
    g = panel(S_side, ear, [], np.arange(1.7, 2.1, 0.1), np.arange(2.45, Z_TOP, 0.1), m='paint', flange=0.022, fillet=0.005, offset=0.022)
    emit_lr(g, 'deflector_ear', 'Body')


def build_roof():
    # roof plate with rounded edge, mostly hidden below the deflector
    n = 60
    a_side_end = a_up_side(S_REAR - 0.03, Z_TOP)
    aa = np.concatenate([np.linspace(-a_side_end, -(A1U + ARC_U), 6)[:-1], -(A1U + np.linspace(ARC_U, 0, 7))[:-1], np.linspace(-A1U, A1U, 13)[:-1],
                         A1U + np.linspace(0, ARC_U, 7)[:-1], np.linspace(A1U + ARC_U, a_side_end, 6)])
    base = S_up(aa, np.full(len(aa), Z_TOP))
    # outward horizontal normals
    eps = 1e-4
    tg = S_up(aa + eps, np.full(len(aa), Z_TOP)) - S_up(aa - eps, np.full(len(aa), Z_TOP))
    nh = np.stack([-tg[:, 1], tg[:, 0], 0 * tg[:, 0]], axis=1)   # rotate tangent -90deg about z: (tx,ty)->(ty,-tx) ; choose sign below
    nh = np.stack([tg[:, 1], -tg[:, 0], 0 * tg[:, 0]], axis=1)
    nh /= np.linalg.norm(nh, axis=1, keepdims=True)
    r = 0.045
    rings = []; nrm = []
    for k in range(5):
        ph = (PI / 2) * k / 4
        rings.append(base - nh * (r * (1 - math.cos(ph))) + np.array([0, 0, r * math.sin(ph)]))
        nrm.append(nh * math.cos(ph) + np.array([0, 0, math.sin(ph)]))
    v = np.vstack(rings); vn = np.vstack(nrm)
    m = len(aa)
    f = []
    for k in range(4):
        for i in range(m - 1):
            a = k * m + i; b = k * m + i + 1; c = (k + 1) * m + i + 1; d = (k + 1) * m + i
            f.append((a, b, c, d))
    # roof plate
    top = rings[-1]
    f.append(tuple(range(4 * m, 5 * m)))
    g = Geo(v, f, ['paint'] * len(f), vn)
    emit(g, 'roof', 'Body', td=0.4, recalc=False)


def build():
    build_shell()
    build_glass_side()
    build_bumper()
    build_deflector()
    build_roof()
