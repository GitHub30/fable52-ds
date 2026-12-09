"""Painted shell (Body), skirt band, window band, glazing, doors, wheel-arch mouldings."""
import math, numpy as np
from lib import *
from shell import *


def dedupe(pts, eps=1e-6):
    out = []
    for p in pts:
        if not out or np.linalg.norm(np.asarray(p) - np.asarray(out[-1])) > eps:
            out.append(tuple(p))
    if len(out) > 1 and np.linalg.norm(np.asarray(out[0]) - np.asarray(out[-1])) < eps:
        out.pop()
    return np.array(out)


def rect(u0, u1, z0, z1, r=0.0, n=4, maxseg=0.05):
    p = np.array([(u0, z0), (u1, z0), (u1, z1), (u0, z1)])
    if r > 0:
        p = rpoly(p, r, n)
    return resample_closed(p, maxseg)


def s2u_poly(poly_sz, side):
    p = np.asarray(poly_sz, dtype=np.float64).copy()
    p[:, 0] = us(p[:, 0], side)
    return p


# ----------------------------------------------------------------------------- outlines
def side_notches(side):
    n = [('arch', S_FA), ('arch', S_RA)]
    if side > 0:
        n += [('door', (FD_S0, FD_S1)), ('door', (MD_S0, MD_S1))]
    return sorted(n, key=lambda k: k[1] if k[0] == 'arch' else k[1][0])


def side_outline(side, z_bot=Z_SK, z_top=ZSH, door_top=D_Z1, top_ring=True):
    pts = [(S_SF, z_bot)]
    for kind, v in side_notches(side):
        if kind == 'door':
            s0, s1 = v
            pts += [(s0, z_bot), (s0, door_top), (s1, door_top), (s1, z_bot)]
        else:
            if z_bot < ARCH_ZC + ARCH_R:
                pts += [tuple(p) for p in arch_poly(v, z_bot)]
    pts.append((S_SR, z_bot))
    pts = resample_closed(dedupe(pts), 0.25)[:-0] if False else dedupe(pts)
    # densify the bottom run
    bot = resample_open(pts, 0.25)
    zs = Z_SEAM[(Z_SEAM > z_bot + 1e-6) & (Z_SEAM < z_top - 1e-6)] if top_ring else np.linspace(z_bot, z_top, 12)[1:-1]
    rear = [(S_SR, z) for z in zs]
    if top_ring:
        ring = RING_L[(RING_L >= US0 - 1e-9) & (RING_L <= US1 + 1e-9)]
        top = [(S_SF + (u - US0), z_top) for u in ring[::-1]]
    else:
        top = [(s, z_top) for s in np.linspace(S_SR, S_SF, 100)]
    front = [(S_SF, z) for z in zs[::-1]]
    poly = np.vstack([bot, rear, top, front])
    return s2u_poly(dedupe(poly), side)


def end_outline(front=True, z_bot=Z_SK):
    """Front patch in (u, z) or rear patch in (t, z)."""
    if front:
        ring = RING[(RING >= -US0 - 1e-9) & (RING <= US0 + 1e-9)]
        u0, u1 = -US0, US0
        top = ring[::-1]
    else:
        tr = np.where(RING > 0, RING, RING + 2 * UTOT)
        tr = np.concatenate([tr, [UTOT]])
        tr = np.unique(tr[(tr >= US1 - 1e-9) & (tr <= 2 * UTOT - US1 + 1e-9)])
        u0, u1 = US1, 2 * UTOT - US1
        top = tr[::-1]
    zs = Z_SEAM[(Z_SEAM > z_bot + 1e-6) & (Z_SEAM < ZSH - 1e-6)]
    bot = resample_open([(u0, z_bot), (u1, z_bot)], 0.1)
    poly = np.vstack([bot, [(u1, z) for z in zs], [(u, ZSH) for u in top], [(u0, z) for z in zs[::-1]]])
    return dedupe(poly)


# front openings (u, z)
WS_U, WS_Z0, WS_Z1 = 1.195, 1.095, 2.335          # windscreen
DB_U, DB_Z0, DB_Z1 = 0.905, 2.405, 2.665          # destination box
HL_U0, HL_U1, HL_Z0, HL_Z1 = 0.655, UF + 0.17, 0.555, 0.905   # headlamp recesses
LID_U, LID_Z0, LID_Z1 = 0.600, 0.600, 1.035       # front lid (panel gap)
# rear openings (lateral x, z) - converted to t at build time
RW_X, RW_Z0, RW_Z1 = 0.900, 1.745, 2.455          # rear window
EH_X, EH_Z0, EH_Z1 = 0.735, 0.560, 1.420          # engine hatch


def front_holes():
    ws = rect(-WS_U, WS_U, WS_Z0, WS_Z1, 0.075, 5)
    db = rect(-DB_U, DB_U, DB_Z0, DB_Z1, 0.05, 4)
    hl = [rect(HL_U0, HL_U1, HL_Z0, HL_Z1, 0.04, 3), rect(-HL_U1, -HL_U0, HL_Z0, HL_Z1, 0.04, 3)]
    return ws, db, hl


def rear_rect(x0, x1, z0, z1, r=0.0, n=4):
    """Rectangle on the rear face given in lateral x (left positive) -> (t, z) polygon."""
    p = rect(x0, x1, z0, z1, r, n, 0.04)
    t = rear_t(p[:, 0], p[:, 1])
    return np.column_stack([t, p[:, 1]])


def louvre_slots(x0, x1, z0, z1, n, slot_h=0.016):
    pitch = (z1 - z0) / n
    out = []
    for i in range(n):
        zc = z0 + pitch * (i + 0.5)
        out.append(rect(x0, x1, zc - slot_h / 2, zc + slot_h / 2, slot_h * 0.45, 2, 0.06))
    return out


# side hatches (s0, s1, z0, z1) per side
HATCH_L = [(3.06, 4.58, 0.560, 1.120), (8.40, 9.92, 0.560, 1.160)]
HATCH_R = [(3.06, 4.58, 0.560, 1.120), (5.15, 6.75, 0.560, 1.120), (8.40, 9.92, 0.560, 1.160)]
RAD_GRILLE = (8.62, 9.70, 0.80, 1.08)     # radiator louvre in the right rear hatch


# ----------------------------------------------------------------------------- Body
def body_panels():
    out = []
    G = 0.0045     # panel gap
    # front
    ws, db, hl = front_holes()
    lid = rect(-LID_U, LID_U, LID_Z0, LID_Z1, 0.03, 3)
    outer = end_outline(True)
    gu = np.concatenate([np.linspace(-US0, -0.9, 9), np.linspace(-0.85, 0.85, 12), np.linspace(0.9, US0, 9)])
    gz = np.linspace(Z_SK, ZSH, 25)
    out.append(panel(wall, outer, [ws, db, lid] + hl, gu, gz, m='paint', outer_flange=False))
    lid_in = offset_poly(lid, -G)
    out.append(panel(wall, lid_in, [], np.linspace(-0.6, 0.6, 9), np.linspace(0.6, 1.05, 5), m='paint'))
    # sides
    for side in (1, -1):
        holes = []
        bays = BAYS_L if side > 0 else BAYS_R
        for s0, s1 in bays:
            holes.append(s2u_poly(rect(s0, s1, Z_WIN0, Z_WIN1, 0.05, 4), side))
        hatches = HATCH_L if side > 0 else HATCH_R
        for s0, s1, z0, z1 in hatches:
            h = s2u_poly(rect(s0, s1, z0, z1, 0.035, 3), side)
            holes.append(h)
            inner = offset_poly(h, -G)
            hh = []
            if side < 0 and abs(s0 - 8.40) < 1e-6:
                a0, a1, b0, b1 = RAD_GRILLE
                hh = [s2u_poly(p, side) for p in louvre_slots(a0, a1, b0, b1, 9, 0.014)]
            out.append(panel(wall, inner, hh, np.sort(us(np.linspace(s0, s1, 6), side)), np.linspace(z0, z1, 4), m='paint'))
        outer = side_outline(side)
        gu = np.sort(us(np.arange(0.5, 10.1, 0.30), side))
        gz = np.linspace(Z_SK, ZSH, 13)
        out.append(panel(wall, outer, holes, gu, gz, m='paint', outer_flange=False))
    # rear
    rw = rear_rect(-RW_X, RW_X, RW_Z0, RW_Z1, 0.07, 5)
    eh = rear_rect(-EH_X, EH_X, EH_Z0, EH_Z1, 0.03, 3)
    outer = end_outline(False)
    gt = np.concatenate([np.linspace(US1, US1 + UC + 0.1, 8), np.linspace(UTOT - 0.85, UTOT + 0.85, 12), np.linspace(UTOT + UF - 0.1, 2 * UTOT - US1, 8)])
    out.append(panel(wall_t, outer, [rw, eh], gt, np.linspace(Z_SK, ZSH, 25), m='paint', outer_flange=False))
    slots = []
    for i in range(4):
        x0 = -0.62 + i * 0.315
        slots += louvre_slots(x0, x0 + 0.255, 1.08, 1.33, 7, 0.013)
    slots_t = [np.column_stack([rear_t(p[:, 0], p[:, 1]), p[:, 1]]) for p in slots]
    out.append(panel(wall_t, offset_poly(eh, -G), slots_t, np.linspace(UTOT - 0.8, UTOT + 0.8, 10), np.linspace(0.56, 1.42, 7), m='paint'))
    # roof edge and roof
    strip = grid(roof_strip, RING, np.linspace(0, PI / 2, 9), m='paint', wrap_u=True)
    out.append(strip)
    top = roof_strip(RING, np.full(len(RING), PI / 2))[:, :2]
    gx, gy = np.meshgrid(np.linspace(-1.0, 1.0, 9), np.linspace(FRONT + 0.3, -FRONT - 0.3, 36))
    pv, tris = cdt(top, [], np.column_stack([gx.ravel(), gy.ravel()]))
    v = np.column_stack([pv, np.full(len(pv), ZT)])
    g = Geo(v, [tuple(int(i) for i in t) for t in tris], ['paint'] * len(tris), vn=np.tile([0, 0, 1.0], (len(pv), 1)))
    out.append(g)
    return out


# ----------------------------------------------------------------------------- skirt band (Details, dark grey)
def skirt():
    """Lower protector band round the sides and the rear (pieces between the doors and wheel arches)."""
    z0, z1 = ZB, Z_SK + 0.016
    ra = math.sqrt(ARCH_R ** 2 - (z1 - ARCH_ZC) ** 2) - 0.004
    tl = lambda s: float(us(s, 1))
    tr = lambda s: float(2 * UTOT - us(s, 1))
    pieces = [(tl(FD_S1), tl(S_FA - ra)), (tl(S_FA + ra), tl(MD_S0)), (tl(MD_S1), tl(S_RA - ra)),
              (tl(S_RA + ra), US1), (2 * UTOT - US1, tr(S_RA + ra)), (tr(S_RA - ra), tr(S_FA + ra)), (tr(S_FA - ra), tr(0.36))]
    out = []
    for a, b in pieces:
        poly = rect(a, b, z0, z1, 0.008, 2, 0.10)
        out.append(slab(wall_t, poly, -0.006, 0.008, 'skirt', maxseg=0.10))
    return join(out)


# ----------------------------------------------------------------------------- window band, glazing
def window_band():
    det = []; gl = []
    fn_b = offset_fn(wall, -0.012)
    fn_g = offset_fn(wall, -0.0045)
    for side in (1, -1):
        bays = BAYS_L if side > 0 else BAYS_R
        panes = PANES_L if side > 0 else PANES_R
        for s0, s1 in bays:
            outer = s2u_poly(rect(s0 - 0.02, s1 + 0.02, Z_WIN0 - 0.02, Z_WIN1 + 0.02, 0.06, 4), side)
            holes = []
            for p0, p1 in panes:
                if p0 >= s0 and p1 <= s1:
                    holes.append(s2u_poly(rect(p0, p1, Z_WIN0 + 0.055, Z_SPLIT - 0.012, 0.035, 3), side))
                    holes.append(s2u_poly(rect(p0, p1, Z_SPLIT + 0.012, Z_WIN1 - 0.055, 0.035, 3), side))
            det.append(panel(fn_b, outer, holes, np.sort(us(np.arange(s0, s1, 0.25), side)), np.linspace(Z_WIN0, Z_WIN1, 4), m='black_satin', flange=0.0))
            go = s2u_poly(rect(s0 + 0.004, s1 - 0.004, Z_WIN0 + 0.004, Z_WIN1 - 0.004, 0.046, 4), side)
            gl.append(panel(fn_g, go, [], np.sort(us(np.linspace(s0, s1, 12), side)), np.linspace(Z_WIN0, Z_WIN1, 5), m='M_glass_window', flange=0.0))
    return det, gl


def windscreen():
    det = []; gl = []
    ws, db, hl = front_holes()
    fn_b = offset_fn(wall, -0.013)
    fn_g = offset_fn(wall, -0.0045)
    big = offset_poly(ws, 0.02)
    vis = rect(-WS_U + 0.055, WS_U - 0.055, WS_Z0 + 0.06, WS_Z1 - 0.07, 0.05, 4)
    det.append(panel(fn_b, big, [vis], None, None, m='black_gloss', flange=0.0))
    gl.append(panel(fn_g, offset_poly(ws, -0.004), [], np.linspace(-1, 1, 17), np.linspace(1.1, 2.33, 8), m='M_glass_clear', flange=0.0))
    return det, gl


def rear_window():
    det = []; gl = []
    rw = rear_rect(-RW_X, RW_X, RW_Z0, RW_Z1, 0.07, 5)
    fn_b = offset_fn(wall_t, -0.013)
    fn_g = offset_fn(wall_t, -0.0045)
    vis = rear_rect(-RW_X + 0.05, RW_X - 0.05, RW_Z0 + 0.05, RW_Z1 - 0.06, 0.05, 4)
    det.append(panel(fn_b, offset_poly(rw, 0.02), [vis], None, None, m='black_gloss', flange=0.0))
    gl.append(panel(fn_g, offset_poly(rw, -0.004), [], np.linspace(UTOT - 1, UTOT + 1, 13), np.linspace(1.7, 2.5, 5), m='M_glass_window', flange=0.0))
    return det, gl


# ----------------------------------------------------------------------------- doors
def door_leaf(s0, s1, z0, z1, side=1, lower_glass=True, rail_z=1.02):
    """One glazed door leaf in the side plane (outer face at the wall surface - 6 mm)."""
    det = []; gl = []
    fw = 0.048
    outer = s2u_poly(rect(s0, s1, z0, z1, 0.02, 2, 0.06), side)
    holes = [s2u_poly(rect(s0 + fw, s1 - fw, rail_z + 0.035, z1 - fw - 0.01, 0.03, 3, 0.06), side)]
    if lower_glass:
        holes.append(s2u_poly(rect(s0 + fw, s1 - fw, z0 + 0.075, rail_z - 0.035, 0.03, 3, 0.06), side))
    det.append(slab(wall, outer, -0.050, -0.007, 'black_satin', holes=holes, maxseg=0.06))
    fn_g = offset_fn(wall, -0.026)
    for h in holes:
        gl.append(panel(fn_g, offset_poly(h, 0.012), [], None, None, m='M_glass_window', flange=0.0))
    # rubber edge seal on the closing edge
    return det, gl


def doors():
    det = []; gl = []
    # door frames (black jamb ring)
    for s0, s1 in ((FD_S0, FD_S1), (MD_S0, MD_S1)):
        o = s2u_poly(rect(s0 - 0.022, s1 + 0.022, D_Z0 - 0.01, D_Z1 + 0.022, 0.02, 2), 1)
        i = s2u_poly(rect(s0 + 0.012, s1 - 0.012, D_Z0 - 0.02, D_Z1 - 0.012, 0.015, 2), 1)
        # open at the bottom: build as U-shape by extending the inner hole below the outer
        o2 = s2u_poly(np.array([(s0 - 0.022, D_Z0 - 0.002), (s1 + 0.022, D_Z0 - 0.002), (s1 + 0.022, D_Z1 + 0.022), (s0 - 0.022, D_Z1 + 0.022)]), 1)
        u_shape = s2u_poly(np.array([(s0 - 0.022, D_Z0), (s0 + 0.012, D_Z0), (s0 + 0.012, D_Z1 - 0.012), (s1 - 0.012, D_Z1 - 0.012),
                                     (s1 - 0.012, D_Z0), (s1 + 0.022, D_Z0), (s1 + 0.022, D_Z1 + 0.022), (s0 - 0.022, D_Z1 + 0.022)]), 1)
        det.append(slab(wall, resample_closed(u_shape, 0.08), -0.075, -0.010, 'black_satin', maxseg=0.08))
    # front door: two leaves (folding door)
    mid = 0.5 * (FD_S0 + FD_S1)
    for a, b in ((FD_S0 + 0.012, mid - 0.004), (mid + 0.004, FD_S1 - 0.012)):
        d, g = door_leaf(a, b, D_Z0 + 0.02, D_Z1 - 0.014, 1, True, 0.98)
        det += d; gl += g
    # middle door: two leaves
    mid = 0.5 * (MD_S0 + MD_S1)
    for a, b in ((MD_S0 + 0.012, mid - 0.004), (mid + 0.004, MD_S1 - 0.012)):
        d, g = door_leaf(a, b, D_Z0 + 0.02, D_Z1 - 0.014, 1, True, 1.00)
        det += d; gl += g
    # centre rubber seals
    for s in (0.5 * (FD_S0 + FD_S1), 0.5 * (MD_S0 + MD_S1)):
        o = s2u_poly(rect(s - 0.010, s + 0.010, D_Z0 + 0.03, D_Z1 - 0.03, 0.006, 1, 0.1), 1)
        det.append(slab(wall, o, -0.045, -0.004, 'rubber', maxseg=0.1))
    # sill tread plates
    for s0, s1 in ((FD_S0, FD_S1), (MD_S0, MD_S1)):
        y0, y1 = Y(s0), Y(s1)
        det.append(box(W0 - 0.30, W0 + 0.002, y0 + 0.01, y1 - 0.01, D_Z0 - 0.02, D_Z0, 'alu_tread'))
        det.append(box(W0 - 0.004, W0 + 0.004, y0 + 0.01, y1 - 0.01, ZB, D_Z0 - 0.02, 'black_satin'))
        # yellow nosing strip
        det.append(box(W0 - 0.06, W0 - 0.005, y0 + 0.015, y1 - 0.015, D_Z0, D_Z0 + 0.003, 'floor_yellow'))
    return det, gl


# ----------------------------------------------------------------------------- arch mouldings
def arch_mouldings():
    out = []
    prof = [(-0.040, -0.030), (-0.002, -0.006), (0.008, 0.0), (0.008, 0.020), (0.0, 0.034), (-0.010, 0.040)]
    # profile: (outward offset d, radial offset from the opening edge r); swept along the arch in (s, z)
    for side in (1, -1):
        for sc in (S_FA, S_RA):
            pts = arch_poly(sc, ZB - 0.0, 30)
            pts = pts[1:-1]
            # extend straight sides down to ZB
            path = [(sc - ARCH_R, ZB)] + [tuple(p) for p in pts] + [(sc + ARCH_R, ZB)]
            path = dedupe(path)
            V = []; F = []
            n = len(path)
            for i, (s, z) in enumerate(path):
                # radial direction (away from the arch centre) in (s, z)
                if z > ARCH_ZC + 1e-6:
                    rd = np.array([s - sc, z - ARCH_ZC]); rd /= np.linalg.norm(rd)
                else:
                    rd = np.array([np.sign(s - sc), 0.0])
                for d, r in prof:
                    ss = s + rd[0] * r; zz = z + rd[1] * r
                    u = us(ss, side)
                    p = wall(np.array([u]), np.array([zz]))[0]
                    nrm = plan_out(np.array([u]), np.array([zz]))[0]
                    V.append(p + nrm * d)
            k = len(prof)
            for i in range(n - 1):
                for j in range(k - 1):
                    a = i * k + j; b = (i + 1) * k + j
                    F.append((a, b, b + 1, a + 1) if side > 0 else (a, a + 1, b + 1, b))
            out.append(Geo(np.array(V), F, ['black_plastic'] * len(F)))
    return out


def build():
    for i, g in enumerate(body_panels()):
        emit(g, f'body_{i}', 'Body', td=1.0, recalc=False)
    emit(skirt(), 'skirt', 'Details', td=0.7, sharp=40)
    d, g = window_band()
    for i, x in enumerate(d):
        emit(x, f'winband_{i}', 'Details', td=0.5, recalc=False)
    for i, x in enumerate(g):
        emit(x, f'sideglass_{i}', 'Glass', recalc=False)
    d, g = windscreen()
    emit(d[0], 'ws_frit', 'Details', td=0.5, recalc=False)
    emit(g[0], 'windscreen', 'Glass', recalc=False)
    d, g = rear_window()
    emit(d[0], 'rw_frit', 'Details', td=0.5, recalc=False)
    emit(g[0], 'rear_glass', 'Glass', recalc=False)
    d, g = doors()
    emit(join(d), 'doors', 'Details', td=0.8, sharp=40)
    emit(join(g), 'door_glass', 'Glass', recalc=False)
    emit(join(arch_mouldings()), 'arch_mouldings', 'Details', td=0.8, sharp=50, recalc=True)
