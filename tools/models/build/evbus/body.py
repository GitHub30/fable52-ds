"""Painted shell (Body, livery mapped through the shell parameters), glazing with frit, doors, arch lips."""
import math, numpy as np
from lib import *
from shell import *
import livery

LIV = None


def L_():
    global LIV
    if LIV is None:
        LIV = livery.livery_mat()
    return LIV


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


def circ(uc, zc, r, n=28):
    a = np.linspace(0, 2 * PI, n, endpoint=False)
    return np.column_stack([uc + r * np.cos(a), zc + r * np.sin(a)])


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


def side_outline(side, z_bot=ZB, z_top=ZSH):
    pts = [(S_SF, z_bot)]
    for kind, v in side_notches(side):
        if kind == 'door':
            s0, s1 = v
            pts += [(s0, z_bot), (s0, D_Z1), (s1, D_Z1), (s1, z_bot)]
        else:
            pts += [tuple(p) for p in arch_poly(v, z_bot)]
    pts.append((S_SR, z_bot))
    pts = dedupe(pts)
    bot = resample_open(pts, 0.20)
    zs = Z_SEAM[(Z_SEAM > z_bot + 1e-6) & (Z_SEAM < z_top - 1e-6)]
    rear = [(S_SR, z) for z in zs]
    ring = RING_L[(RING_L >= US0 - 1e-9) & (RING_L <= US1 + 1e-9)]
    top = [(S_SF + (u - US0), z_top) for u in ring[::-1]]
    front = [(S_SF, z) for z in zs[::-1]]
    poly = np.vstack([bot, rear, top, front])
    return s2u_poly(dedupe(poly), side)


def end_outline(front=True, z_bot=ZB):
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
WS_U, WS_Z0, WS_Z1 = UF + 0.215, 1.020, 2.400        # windscreen
DB_U, DB_Z0, DB_Z1 = 0.585, 2.455, 2.635            # destination display
HL_X, HL_Z, HL_R = 0.790, 0.655, 0.108              # round headlamp clusters (x, z, radius)
Z_FRONT_BOT = 0.43                                   # front panel bottom (bumper below)
# rear openings (lateral x, z)
RW_X, RW_Z0, RW_Z1 = 0.760, 1.760, 2.500             # rear window
RH_X, RH_Z0, RH_Z1 = 0.700, 0.540, 1.500             # rear battery / service hatch
RL_X = 0.985                                         # rear lamp stack lateral position
RL_Z = (1.175, 1.035, 0.895)                         # amber / red / red
RV_Z = 0.640                                         # reversing lamp
RL_R = 0.056
Z_REAR_BOT = 0.45


def front_holes():
    ws = rect(-WS_U, WS_U, WS_Z0, WS_Z1, 0.085, 5)
    db = rect(-DB_U, DB_U, DB_Z0, DB_Z1, 0.04, 4)
    hl = [circ(float(uf_x(sx * HL_X, HL_Z)), HL_Z, HL_R) for sx in (1, -1)]
    return ws, db, hl


def rear_rect(x0, x1, z0, z1, r=0.0, n=4):
    p = rect(x0, x1, z0, z1, r, n, 0.04)
    t = rear_t(p[:, 0], p[:, 1])
    return np.column_stack([t, p[:, 1]])


def rear_lamp_holes():
    out = []
    for sx in (1, -1):
        for z in RL_Z:
            out.append(circ(float(rear_t(sx * RL_X, z)), z, RL_R + 0.008, 24))
        out.append(circ(float(rear_t(sx * RL_X, RV_Z)), RV_Z, 0.044, 20))
    return out


def win_holes(side):
    out = []
    for s0, s1, z0, z1 in (WIN_L if side > 0 else WIN_R):
        out.append(s2u_poly(rect(s0, s1, z0, z1, 0.055, 4), side))
    return out


# ----------------------------------------------------------------------------- Body
def body_panels():
    out = []
    G = 0.0045
    lv = L_()
    # front
    ws, db, hl = front_holes()
    outer = end_outline(True, Z_FRONT_BOT)
    gu = np.concatenate([np.linspace(-US0, -0.95, 8), np.linspace(-0.9, 0.9, 12), np.linspace(0.95, US0, 8)])
    gz = np.linspace(Z_FRONT_BOT, ZSH, 22)
    out.append(panel(wall, outer, [ws, db] + hl, gu, gz, m=lv, outer_flange=False, uvp=True))
    # sides
    for side in (1, -1):
        holes = win_holes(side)
        if side < 0:
            ed = s2u_poly(rect(ED_S0, ED_S1, ED_Z0, ED_Z1, 0.035, 3), side)
            holes.append(ed)
            inner = offset_poly(ed, -G)
            wh = s2u_poly(rect(ED_S0 + 0.07, ED_S1 - 0.07, 1.32, 2.44, 0.05, 4), side)
            out.append(panel(wall, inner, [wh], np.sort(us(np.linspace(ED_S0, ED_S1, 5), side)), np.linspace(ED_Z0, ED_Z1, 9), m=lv, uvp=True))
        outer = side_outline(side)
        gu = np.sort(us(np.arange(0.45, 6.6, 0.25), side))
        gz = np.linspace(ZB, ZSH, 14)
        out.append(panel(wall, outer, holes, gu, gz, m=lv, outer_flange=False, uvp=True))
    # rear
    rw = rear_rect(-RW_X, RW_X, RW_Z0, RW_Z1, 0.09, 5)
    rh = rear_rect(-RH_X, RH_X, RH_Z0, RH_Z1, 0.04, 3)
    outer = end_outline(False, Z_REAR_BOT)
    gt = np.concatenate([np.linspace(US1, US1 + UC + 0.1, 8), np.linspace(UTOT - 0.8, UTOT + 0.8, 12), np.linspace(UTOT + UF - 0.1, 2 * UTOT - US1, 8)])
    out.append(panel(wall_t, outer, [rw, rh] + rear_lamp_holes(), gt, np.linspace(Z_REAR_BOT, ZSH, 22), m=lv, outer_flange=False, uvp=True))
    out.append(panel(wall_t, offset_poly(rh, -G), [], np.linspace(UTOT - 0.7, UTOT + 0.7, 9), np.linspace(RH_Z0, RH_Z1, 7), m=lv, uvp=True))
    # roof edge (decal v continues the wall image upwards along the arc)
    phs = np.linspace(0, PI / 2, 9)
    strip = grid(roof_strip, RING, phs, m=lv, wrap_u=True)
    U, PH = np.meshgrid(RING, phs, indexing='ij')
    strip.duv = np.column_stack([U.ravel(), ZSH + RR * PH.ravel()])
    out.append(strip)
    top = roof_strip(RING, np.full(len(RING), PI / 2))[:, :2]
    gx, gy = np.meshgrid(np.linspace(-0.9, 0.9, 7), np.linspace(FRONT + 0.3, -FRONT - 0.3, 24))
    pv, tris = cdt(top, [], np.column_stack([gx.ravel(), gy.ravel()]))
    v = np.column_stack([pv, np.full(len(pv), ZT)])
    g = Geo(v, [tuple(int(i) for i in t) for t in tris], ['roof_paint'] * len(tris), vn=np.tile([0, 0, 1.0], (len(pv), 1)))
    out.append(g)
    return out


def door_panels():
    """Opaque lower panels of the two plug doors (painted, livery continues), set 4 mm inside the wall."""
    out = []
    fn = offset_fn(wall, -0.004)
    for s0, s1 in ((FD_S0, FD_S1), (MD_S0, MD_S1)):
        o = s2u_poly(rect(s0 + 0.012, s1 - 0.012, D_Z0 + 0.02, D_RAIL, 0.02, 2), 1)
        out.append(panel(fn, o, [], np.sort(us(np.linspace(s0, s1, 6), 1)), np.linspace(D_Z0, D_RAIL, 6), m=L_(), uvp=True, flange=0.03))
    return out


# ----------------------------------------------------------------------------- glazing
def side_glazing():
    det = []; gl = []
    fn_b = offset_fn(wall, -0.012)
    fn_g = offset_fn(wall, -0.0045)
    for side in (1, -1):
        for s0, s1, z0, z1 in (WIN_L if side > 0 else WIN_R):
            outer = s2u_poly(rect(s0 - 0.02, s1 + 0.02, z0 - 0.02, z1 + 0.02, 0.07, 4), side)
            vis = s2u_poly(rect(s0 + 0.035, s1 - 0.035, z0 + 0.035, z1 - 0.04, 0.035, 3), side)
            det.append(panel(fn_b, outer, [vis], None, None, m='black_gloss', flange=0.0))
            go = s2u_poly(rect(s0 + 0.004, s1 - 0.004, z0 + 0.004, z1 - 0.004, 0.051, 4), side)
            gl.append(panel(fn_g, go, [], np.sort(us(np.linspace(s0, s1, max(3, int((s1 - s0) / 0.2))), side)), np.linspace(z0, z1, 5), m='M_glass_window', flange=0.0))
            # sliding vent frame in the upper part of the big windows
            if z1 - z0 > 1.0 and s1 - s0 > 0.7:
                fz = z1 - 0.40
                bars = [s2u_poly(rect(s0 + 0.06, s1 - 0.06, fz - 0.012, fz + 0.012, 0.0, 1, 0.1), side),
                        s2u_poly(rect(0.5 * (s0 + s1) - 0.012, 0.5 * (s0 + s1) + 0.012, fz, z1 - 0.06, 0.0, 1, 0.1), side)]
                for b in bars:
                    det.append(slab(wall, b, -0.0025, 0.0005, 'black_satin', maxseg=0.1))
        if side < 0:     # emergency door glass (window in the door panel)
            s0, s1, z0, z1 = ED_S0 + 0.07, ED_S1 - 0.07, 1.32, 2.44
            outer = s2u_poly(rect(s0 - 0.015, s1 + 0.015, z0 - 0.015, z1 + 0.015, 0.06, 4), side)
            vis = s2u_poly(rect(s0 + 0.03, s1 - 0.03, z0 + 0.03, z1 - 0.03, 0.03, 3), side)
            det.append(panel(fn_b, outer, [vis], None, None, m='black_gloss', flange=0.0))
            gl.append(panel(fn_g, s2u_poly(rect(s0 + 0.004, s1 - 0.004, z0 + 0.004, z1 - 0.004, 0.046, 4), side), [], None, None, m='M_glass_window', flange=0.0))
    return det, gl


def windscreen():
    det = []; gl = []
    ws, db, hl = front_holes()
    fn_b = offset_fn(wall, -0.013)
    fn_g = offset_fn(wall, -0.0045)
    big = offset_poly(ws, 0.02)
    vis = rect(-WS_U + 0.05, WS_U - 0.05, WS_Z0 + 0.13, WS_Z1 - 0.05, 0.06, 4)
    det.append(panel(fn_b, big, [vis], None, None, m='black_gloss', flange=0.0))
    gl.append(panel(fn_g, offset_poly(ws, -0.004), [], np.linspace(-1.0, 1.0, 17), np.linspace(1.05, 2.38, 8), m='M_glass_clear', flange=0.0))
    return det, gl


def rear_window():
    det = []; gl = []
    rw = rear_rect(-RW_X, RW_X, RW_Z0, RW_Z1, 0.09, 5)
    fn_b = offset_fn(wall_t, -0.013)
    fn_g = offset_fn(wall_t, -0.0045)
    vis = rear_rect(-RW_X + 0.05, RW_X - 0.05, RW_Z0 + 0.05, RW_Z1 - 0.06, 0.06, 4)
    det.append(panel(fn_b, offset_poly(rw, 0.02), [vis], None, None, m='black_gloss', flange=0.0))
    gl.append(panel(fn_g, offset_poly(rw, -0.004), [], np.linspace(UTOT - 0.8, UTOT + 0.8, 11), np.linspace(RW_Z0, RW_Z1, 5), m='M_glass_window', flange=0.0))
    return det, gl


# ----------------------------------------------------------------------------- doors
def doors():
    det = []; gl = []
    for s0, s1 in ((FD_S0, FD_S1), (MD_S0, MD_S1)):
        # jamb ring (black, open at the bottom)
        u_shape = s2u_poly(np.array([(s0 - 0.022, D_Z0), (s0 + 0.010, D_Z0), (s0 + 0.010, D_Z1 - 0.010), (s1 - 0.010, D_Z1 - 0.010),
                                     (s1 - 0.010, D_Z0), (s1 + 0.022, D_Z0), (s1 + 0.022, D_Z1 + 0.022), (s0 - 0.022, D_Z1 + 0.022)]), 1)
        det.append(slab(wall, resample_closed(u_shape, 0.08), -0.075, -0.010, 'black_satin', maxseg=0.08))
        # door leaf frame: black frame round the glass, flush with the panel
        a, b = s0 + 0.012, s1 - 0.012
        outer = s2u_poly(rect(a, b, D_RAIL - 0.03, D_Z1 - 0.012, 0.02, 2, 0.06), 1)
        hole = s2u_poly(rect(a + 0.045, b - 0.045, D_RAIL + 0.02, D_Z1 - 0.06, 0.03, 3, 0.06), 1)
        det.append(slab(wall, outer, -0.030, -0.004, 'black_satin', holes=[hole], maxseg=0.06))
        # vertical frame stiles down the lower panel edges
        for c0, c1 in ((a, a + 0.035), (b - 0.035, b)):
            det.append(slab(wall, s2u_poly(rect(c0, c1, D_Z0 + 0.02, D_RAIL, 0.0, 1, 0.1), 1), -0.030, -0.002, 'black_satin', maxseg=0.1))
        det.append(slab(wall, s2u_poly(rect(a, b, D_Z0 + 0.012, D_Z0 + 0.045, 0.0, 1, 0.1), 1), -0.030, -0.002, 'black_satin', maxseg=0.1))
        gl.append(panel(offset_fn(wall, -0.016), offset_poly(hole, 0.012), [], None, None, m='M_glass_window', flange=0.0))
        # rubber closing-edge seal and the sill
        det.append(slab(wall, s2u_poly(rect(b - 0.004, b + 0.008, D_Z0 + 0.02, D_Z1 - 0.02, 0.003, 1, 0.1), 1), -0.040, 0.002, 'rubber', maxseg=0.1))
        y0, y1 = Y(s0), Y(s1)
        det.append(box(W0 - 0.28, W0 + 0.003, y0 + 0.01, y1 - 0.01, D_Z0 - 0.02, D_Z0, 'alu_tread'))
        det.append(box(W0 - 0.006, W0 + 0.004, y0 + 0.01, y1 - 0.01, ZB + 0.02, D_Z0 - 0.02, 'black_satin'))
        det.append(box(W0 - 0.06, W0 - 0.004, y0 + 0.015, y1 - 0.015, D_Z0, D_Z0 + 0.003, 'floor_yellow'))
        # door rail cover at the head (outer sliding plug-door track)
        det.append(rbox(W0 - 0.02, W0 + 0.005, y0 - 0.02, y1 + 0.02, D_Z1 + 0.03, D_Z1 + 0.07, 0.008, 'black_satin', 2, axis='y'))
        # small exterior push button / sensor next to the door
        det.append(rbox(W0 - 0.004, W0 + 0.005, y1 + 0.05, y1 + 0.11, 1.05, 1.11, 0.004, 'black_satin', 2, axis='y'))
    # emergency door hardware (right side): flush handle recess and hinges
    yh = Y(ED_S1 - 0.10)
    det.append(rbox(-W0 - 0.005, -W0 + 0.002, yh - 0.11, yh + 0.02, 1.08, 1.14, 0.01, 'chrome_dark', 2, axis='y'))
    for z in (0.75, 1.9):
        det.append(rbox(-W0 - 0.005, -W0 + 0.002, Y(ED_S0) - 0.01, Y(ED_S0) + 0.05, z, z + 0.08, 0.008, 'black_satin', 1, axis='y'))
    return det, gl


# ----------------------------------------------------------------------------- arch lips
def arch_mouldings():
    out = []
    prof = [(-0.040, -0.025), (-0.002, -0.006), (0.003, 0.0), (0.003, 0.018), (0.0, 0.028), (-0.008, 0.034)]
    for side in (1, -1):
        for sc in (S_FA, S_RA):
            pts = arch_poly(sc, ZB, 30)[1:-1]
            path = dedupe([(sc - ARCH_R, ZB)] + [tuple(p) for p in pts] + [(sc + ARCH_R, ZB)])
            V = []; F = []
            n = len(path)
            for i, (s, z) in enumerate(path):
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
    for i, g in enumerate(door_panels()):
        emit(g, f'body_door_{i}', 'Body', td=1.0, recalc=False)
    d, g = side_glazing()
    emit(join(d), 'winframes', 'Details', td=0.5, recalc=False)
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
