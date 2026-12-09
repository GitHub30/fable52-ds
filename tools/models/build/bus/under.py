"""Underbody: closed floor pan, wheelhouse liners, axles and suspension, engine, tanks, mud flaps, dark boxes behind louvres."""
import math, numpy as np
from lib import *
from shell import *
from parts import *

WI = W0 - 0.012                # inner face of the side wall
FX_IN, RX_IN = 0.80, 0.545     # wheelhouse inner walls (|x|)
WELL = 0.63                    # half length of the wheel wells


def floor_pan():
    out = []
    z = ZB + 0.008
    rects = [(-0.545, 0.545, 0.12, 10.33)]
    for sx in (1, -1):
        for x0, x1, s0, s1 in ((0.545, WI, 0.42, S_FA - WELL), (0.545, FX_IN, S_FA - WELL, S_FA + WELL), (0.545, WI, S_FA + WELL, S_RA - WELL),
                               (0.545, WI, S_RA + WELL, 10.12)):
            a, b = sorted((sx * x0, sx * x1))
            rects.append((a, b, s0, s1))
    for x0, x1, s0, s1 in rects:
        out.append(box(x0, x1, Y(s0), Y(s1), z, z + 0.012, 'chassis'))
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
            # inner wall closing the well towards the cabin
            pv, tris = cdt(path, [])
            base = len(v)
            cap = Geo(np.column_stack([np.full(len(pv), x0), Y(pv[:, 0]), pv[:, 1]]),
                      [tuple(int(i) for i in (t if side > 0 else t[::-1])) for t in tris], ['black_plastic'] * len(tris))
            out += [g, cap]
    return out


def front_axle():
    out = []
    sY = Y(S_FA)
    path = [(-0.90, sY, 0.48), (-0.72, sY, 0.46), (-0.55, sY, 0.33), (0.55, sY, 0.33), (0.72, sY, 0.46), (0.90, sY, 0.48)]
    out.append(sweep([(-0.04, -0.055), (0.04, -0.055), (0.04, 0.055), (-0.04, 0.055)], fillet_path(path, 0.12, 4), 'chassis', up=(0, 1, 0)))
    for sx in (1, -1):
        out.append(cyl(0.05, 0.22, 12, 'z', (sx * 0.90, sY, 0.37), m='chassis'))
        out.append(cyl(0.065, 0.06, 12, 'x', (sx * 0.86 - (0.06 if sx < 0 else 0), sY, 0.48), m='chassis'))
        # air spring and shock absorber
        out.append(lathe([(0.0, 0.0), (0.09, 0.0), (0.12, 0.04), (0.125, 0.14), (0.11, 0.20), (0.0, 0.20)], 16, 'z', origin=(sx * 0.66, sY + 0.20, 0.50), m='rubber'))
        out.append(cyl(0.10, 0.03, 12, 'z', (sx * 0.66, sY + 0.20, 0.47), m='chassis'))
        out.append(tube([(sx * 0.68, sY - 0.20, 0.42), (sx * 0.70, sY - 0.25, 0.95)], 0.03, 8, 'steel_dark'))
        # brake chamber
        out.append(cyl(0.065, 0.09, 12, 'y', (sx * 0.80, sY - 0.20, 0.55), m='chassis'))
    # tie rod and drag link
    out.append(tube([(-0.80, sY + 0.17, 0.42), (0.80, sY + 0.17, 0.42)], 0.022, 8, 'steel_dark'))
    out.append(tube([(-0.86, sY - 0.05, 0.50), (-0.80, sY - 0.65, 0.72)], 0.022, 8, 'steel_dark'))
    return out


def rear_axle():
    out = []
    sY = Y(S_RA)
    out.append(cyl(0.075, 1.70, 16, 'x', (-0.85, sY, 0.48), m='chassis'))
    out.append(lathe([(0.0, -0.20), (0.12, -0.18), (0.20, -0.08), (0.21, 0.02), (0.16, 0.14), (0.09, 0.22), (0.0, 0.24)], 18, 'y', origin=(0.0, sY, 0.48), m='chassis'))
    out.append(cyl(0.06, 0.45, 12, 'y', (0.0, sY + 0.2, 0.50), m='chassis'))
    for sx in (1, -1):
        for ds in (-0.32, 0.32):
            out.append(lathe([(0.0, 0.0), (0.10, 0.0), (0.13, 0.04), (0.135, 0.15), (0.12, 0.22), (0.0, 0.22)], 16, 'z', origin=(sx * 0.40, sY + ds, 0.56), m='rubber'))
            out.append(cyl(0.11, 0.03, 12, 'z', (sx * 0.40, sY + ds, 0.53), m='chassis'))
        out.append(box(sx * 0.30, sx * 0.48, sY - 0.40, sY + 0.40, 0.46, 0.56, 'chassis'))
        out.append(tube([(sx * 0.45, sY - 0.10, 0.45), (sx * 0.46, sY - 0.20, 0.80)], 0.03, 8, 'steel_dark'))
        out.append(cyl(0.07, 0.10, 12, 'y', (sx * 0.62, sY + 0.12, 0.40), m='chassis'))
        # trailing arms
        out.append(sweep([(-0.03, -0.05), (0.03, -0.05), (0.03, 0.05), (-0.03, 0.05)], [(sx * 0.42, sY - 0.95, 0.52), (sx * 0.42, sY, 0.47)], 'chassis', up=(0, 0, 1)))
    return out


def powertrain():
    out = []
    y0, y1 = Y(8.70), Y(10.10)
    out.append(rbox(-0.50, 0.50, y0, y1, 0.36, 1.00, 0.05, 'chassis', 2))
    out.append(rbox(-0.32, 0.32, Y(8.10), y0 + 0.02, 0.40, 0.80, 0.08, 'chassis', 2))
    out.append(rbox(-0.30, 0.30, y0 + 0.2, y1 - 0.2, 0.30, 0.37, 0.03, 'steel_dark', 2))
    out.append(cyl(0.05, 1.3, 10, 'y', (0.0, Y(6.9), 0.48), m='steel_dark'))
    # silencer box
    out.append(rbox(-1.10, -0.62, Y(9.45), Y(10.22), 0.33, 0.62, 0.06, 'heatshield', 2))
    # fuel tank between the axles (right side)
    out.append(rbox(-1.15, -0.62, Y(3.15), Y(4.50), 0.30, 0.70, 0.05, 'chassis', 2))
    # air tanks and battery box (left)
    out.append(cyl(0.11, 1.0, 12, 'y', (1.00, Y(3.40), 0.45), m='chassis'))
    out.append(rbox(0.62, 1.15, Y(8.45), Y(9.90), 0.30, 1.10, 0.04, 'chassis', 2))
    # dark compartments behind the rear and side louvres
    out.append(box(-0.75, 0.75, Y(10.05), Y(10.36), 0.56, 1.42, 'black_satin'))
    out.append(box(-1.215, -1.13, Y(8.55), Y(9.80), 0.76, 1.12, 'black_satin'))
    return out


def mud_flaps():
    out = []
    for sc, xin in ((S_FA, 0.88), (S_RA, 0.60)):
        for sx in (1, -1):
            s = sc + WELL - 0.03
            a, b = sorted((sx * xin, sx * (W0 - 0.03)))
            out.append(box(a, b, Y(s) - 0.004, Y(s) + 0.004, 0.17, ZB + 0.10, 'rubber_flap'))
    return out


def build():
    emit(join(floor_pan()), 'floor_pan', 'Details2', td=0.25, sharp=40, recalc=True)
    emit(join(wheelhouse_liners()), 'wheel_liners', 'Details2', td=0.4, sharp=60, recalc=False)
    emit(join(front_axle() + rear_axle()), 'axles', 'Details2', td=0.5, sharp=40, recalc=True)
    emit(join(powertrain()), 'powertrain', 'Details2', td=0.3, sharp=40, recalc=True)
    emit(join(mud_flaps()), 'mud_flaps', 'Details2', td=0.5, sharp=40, recalc=True)
