"""Underbody: closed floor pan, wheelhouse liners, axles and suspension, e-axle motor, battery boxes, mud flaps."""
import math, numpy as np
from lib import *
from shell import *
from parts import *

WI = W0 - 0.012
FX_IN, RX_IN = 0.68, 0.70      # wheelhouse inner walls (|x|)
WELL = 0.52                    # half length of the wheel wells


def floor_pan():
    out = []
    z = ZB + 0.008
    out.append(box(-FX_IN, FX_IN, Y(0.10), Y(6.90), z, z + 0.012, 'chassis'))
    for sx in (1, -1):
        for x0, x1, s0, s1 in ((FX_IN, WI, 0.30, S_FA - WELL), (FX_IN, WI, S_FA + WELL, S_RA - WELL), (RX_IN, WI, S_RA + WELL, 6.82)):
            a, b = sorted((sx * x0, sx * x1))
            out.append(box(a, b, Y(s0), Y(s1), z, z + 0.012, 'chassis'))
    return out


def wheelhouse_liners():
    out = []
    for sc, xin in ((S_FA, FX_IN), (S_RA, RX_IN)):
        path = arch_poly(sc, ZB - 0.005, 28, ARCH_R + 0.01)
        for side in (1, -1):
            x0, x1 = side * xin, side * (W0 - 0.004)
            v = []; f = []
            n = len(path)
            for s, z in path:
                v.append((x0, Y(s), z)); v.append((x1, Y(s), z))
            for i in range(n - 1):
                a, b, c, d = 2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2
                f.append((a, d, c, b) if side > 0 else (a, b, c, d))
            g = Geo(np.array(v), f, ['black_plastic'] * len(f))
            pv, tris = cdt(path, [])
            cap = Geo(np.column_stack([np.full(len(pv), x0), Y(pv[:, 0]), pv[:, 1]]),
                      [tuple(int(i) for i in (t if side > 0 else t[::-1])) for t in tris], ['black_plastic'] * len(tris))
            out += [g, cap]
    return out


def front_axle():
    out = []
    sY = Y(S_FA)
    zc = R_WHEEL
    # independent front suspension: lower arms, uprights, air springs, steering rack
    for sx in (1, -1):
        out.append(sweep([(-0.03, -0.03), (0.03, -0.03), (0.03, 0.03), (-0.03, 0.03)], [(sx * 0.30, sY - 0.18, 0.26), (sx * 0.78, sY, 0.27), (sx * 0.30, sY + 0.18, 0.26)], 'chassis', up=(0, 0, 1)))
        out.append(cyl(0.045, 0.24, 12, 'z', (sx * 0.80, sY, zc - 0.12), m='chassis'))
        out.append(lathe([(0.0, 0.0), (0.075, 0.0), (0.10, 0.04), (0.105, 0.12), (0.09, 0.16), (0.0, 0.16)], 16, 'z', origin=(sx * 0.58, sY + 0.04, 0.34), m='rubber'))
        out.append(tube([(sx * 0.62, sY - 0.15, 0.30), (sx * 0.62, sY - 0.17, 0.62)], 0.025, 8, 'steel_dark'))
        out.append(cyl(0.05, 0.08, 12, 'y', (sx * 0.72, sY - 0.17, 0.42), m='chassis'))      # brake caliper housing
    out.append(tube([(-0.78, sY + 0.14, 0.33), (0.78, sY + 0.14, 0.33)], 0.020, 8, 'steel_dark'))
    out.append(box(-0.30, 0.30, sY - 0.25, sY + 0.25, 0.22, 0.30, 'chassis'))
    return out


def rear_axle():
    out = []
    sY = Y(S_RA)
    out.append(cyl(0.065, 1.50, 16, 'x', (-0.75, sY, R_WHEEL), m='chassis'))
    # central e-axle motor and gearbox
    out.append(lathe([(0.0, -0.18), (0.13, -0.17), (0.18, -0.08), (0.185, 0.06), (0.15, 0.16), (0.0, 0.20)], 18, 'y', origin=(0.0, sY, R_WHEEL), m='chassis'))
    out.append(rbox(-0.26, 0.26, sY + 0.08, sY + 0.42, 0.26, 0.52, 0.05, 'chassis', 2))
    out.append(cyl(0.035, 0.6, 10, 'y', (0.20, sY + 0.30, 0.48), m='orange_pole'))     # HV cable conduit
    for sx in (1, -1):
        for ds in (-0.26, 0.26):
            out.append(lathe([(0.0, 0.0), (0.085, 0.0), (0.11, 0.04), (0.115, 0.13), (0.10, 0.18), (0.0, 0.18)], 16, 'z', origin=(sx * 0.48, sY + ds, 0.42), m='rubber'))
        out.append(box(sx * 0.40, sx * 0.56, sY - 0.34, sY + 0.34, 0.34, 0.42, 'chassis'))
        out.append(tube([(sx * 0.55, sY - 0.08, 0.32), (sx * 0.56, sY - 0.16, 0.62)], 0.025, 8, 'steel_dark'))
        out.append(sweep([(-0.03, -0.04), (0.03, -0.04), (0.03, 0.04), (-0.03, 0.04)], [(sx * 0.48, sY - 0.80, 0.38), (sx * 0.48, sY, 0.36)], 'chassis', up=(0, 0, 1)))
    return out


def batteries():
    out = []
    # traction battery packs between the axles (outboard of the floor beams) and in the rear overhang
    for sx in (1, -1):
        out.append(rbox(sx * 0.30 if sx > 0 else -1.02, 1.02 if sx > 0 else -0.30, Y(1.55), Y(4.95), 0.215, 0.30, 0.03, 'steel_dark', 2))
    out.append(rbox(-0.65, 0.65, Y(6.20), Y(6.85), 0.22, 0.50, 0.04, 'steel_dark', 2))
    for k in range(6):
        out.append(box(-0.60, 0.60, Y(6.25 + k * 0.10), Y(6.25 + k * 0.10) + 0.02, 0.205, 0.22, 'chassis'))
    # dark compartment behind the rear hatch
    out.append(box(-0.72, 0.72, Y(6.86), Y(6.93), 0.50, 1.52, 'black_satin'))
    return out


def mud_flaps():
    out = []
    for sc, xin in ((S_FA, 0.72), (S_RA, 0.72)):
        for sx in (1, -1):
            s = sc + ARCH_R - 0.06
            a, b = sorted((sx * xin, sx * (W0 - 0.03)))
            out.append(box(a, b, Y(s) - 0.004, Y(s) + 0.004, 0.10, ZB + 0.08, 'rubber_flap'))
    return out


def build():
    emit(join(floor_pan()), 'floor_pan', 'Details2', td=0.25, sharp=40, recalc=True)
    emit(join(wheelhouse_liners()), 'wheel_liners', 'Details2', td=0.4, sharp=60, recalc=False)
    emit(join(front_axle() + rear_axle()), 'axles', 'Details2', td=0.5, sharp=40, recalc=True)
    emit(join(batteries()), 'batteries', 'Details2', td=0.3, sharp=40, recalc=True)
    emit(join(mud_flaps()), 'mud_flaps', 'Details2', td=0.5, sharp=40, recalc=True)
