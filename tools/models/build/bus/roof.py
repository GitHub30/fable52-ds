"""Roof equipment: air-conditioning unit, roof hatches, antenna, roof seams."""
import math, numpy as np
from lib import *
from shell import *
from parts import *

AC_S0, AC_S1, AC_HW = 1.72, 4.58, 0.80
Z_AC = 3.050


def loft_rrect(levels, r, n=5, m='white_plastic', cap_top=True):
    """levels: list of (z, x0, x1, y0, y1) rounded rectangles stacked into a closed loft."""
    rings = []
    for z, x0, x1, y0, y1 in levels:
        p = rpoly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], r, n)
        rings.append(np.column_stack([p, np.full(len(p), z)]))
    k = len(rings[0])
    v = np.vstack(rings)
    f = []
    for i in range(len(rings) - 1):
        for j in range(k):
            j2 = (j + 1) % k
            f.append((i * k + j, i * k + j2, (i + 1) * k + j2, (i + 1) * k + j))
    if cap_top:
        top = rings[-1]
        pv, tris = cdt(top[:, :2], [])
        base = len(v)
        v = np.vstack([v, np.column_stack([pv, np.full(len(pv), top[0, 2])])])
        f += [tuple(int(i) + base for i in t) for t in tris]
    return Geo(v, f, [m] * len(f))


def ac_unit():
    det = []
    y0, y1 = Y(AC_S0), Y(AC_S1)
    levels = [(ZT - 0.02, -AC_HW, AC_HW, y0, y1), (ZT + 0.03, -AC_HW, AC_HW, y0, y1), (Z_AC - 0.035, -AC_HW + 0.005, AC_HW - 0.005, y0 + 0.01, y1 - 0.005),
              (Z_AC - 0.010, -AC_HW + 0.03, AC_HW - 0.03, y0 + 0.045, y1 - 0.03), (Z_AC, -AC_HW + 0.07, AC_HW - 0.07, y0 + 0.09, y1 - 0.07)]
    det.append(loft_rrect(levels, 0.13, 5, 'white_plastic'))
    # condenser fans (4 across) in the front section
    for x in (-0.57, -0.19, 0.19, 0.57):
        c = (x, Y(2.10), Z_AC)
        det.append(lathe([(0.165, 0.0005), (0.165, -0.018), (0.150, -0.022), (0.0, -0.022)], 24, 'z', origin=c, m='black_satin'))
        det.append(lathe([(0.168, 0.004), (0.150, 0.004), (0.150, -0.001), (0.168, -0.001)], 24, 'z', origin=c, m='dark_grey'))
        for rr in (0.045, 0.085, 0.125):
            det.append(lathe([(rr + 0.004, 0.003), (rr - 0.004, 0.003), (rr - 0.004, -0.002), (rr + 0.004, -0.002)], 24, 'z', origin=c, m='dark_grey'))
        for k in range(6):
            a = math.radians(30 * k)
            det.append(cbox(c[0], c[1], c[2] + 0.0005, 0.33, 0.007, 0.005, 'dark_grey').rot('Z', 30 * k, c))
        det.append(cyl(0.035, 0.008, 16, 'z', (c[0], c[1], c[2] - 0.006), m='dark_grey'))
    # coil grilles (louvred recesses) on the sides of the rear section
    for side in (1, -1):
        for s0, s1 in ((2.55, 3.45), (3.58, 4.42)):
            x = side * (AC_HW + 0.0015)
            for i in range(6):
                z = ZT + 0.045 + i * 0.020
                det.append(box(x - side * 0.004, x, Y(s0), Y(s1), z, z + 0.010, 'black_satin'))
    # panel seams on the top and centre ridge
    det.append(box(-0.006, 0.006, Y(AC_S0 + 0.62), Y(AC_S1 - 0.10), Z_AC - 0.0005, Z_AC + 0.003, 'light_grey'))
    det.append(box(-AC_HW + 0.08, AC_HW - 0.08, Y(2.44) - 0.004, Y(2.44) + 0.004, Z_AC - 0.0005, Z_AC + 0.002, 'light_grey'))
    # mounting rail
    det.append(box(-AC_HW - 0.01, AC_HW + 0.01, Y(AC_S0) - 0.012, Y(AC_S1) + 0.012, ZT - 0.005, ZT + 0.012, 'dark_grey'))
    return det


def hatches_and_bits():
    det = []; body = []
    for s in (6.45, 8.35):
        c = (0.0, Y(s))
        levels = [(ZT - 0.01, -0.33, 0.33, c[1] - 0.33, c[1] + 0.33), (ZT + 0.012, -0.33, 0.33, c[1] - 0.33, c[1] + 0.33),
                  (ZT + 0.016, -0.325, 0.325, c[1] - 0.325, c[1] + 0.325)]
        det.append(loft_rrect(levels, 0.08, 4, 'dark_grey'))
        levels = [(ZT + 0.016, -0.30, 0.30, c[1] - 0.30, c[1] + 0.30), (ZT + 0.040, -0.295, 0.295, c[1] - 0.295, c[1] + 0.295),
                  (ZT + 0.048, -0.26, 0.26, c[1] - 0.26, c[1] + 0.26)]
        det.append(loft_rrect(levels, 0.07, 4, 'white_plastic'))
        for sx in (-1, 1):
            det.append(cbox(sx * 0.31, c[1] + 0.2, ZT + 0.03, 0.03, 0.06, 0.03, 'steel'))
    # GPS / radio antenna puck
    det.append(lathe([(0.0, ZT + 0.045), (0.035, ZT + 0.04), (0.06, ZT + 0.015), (0.065, ZT - 0.002)], 16, 'z', origin=(-0.45, Y(0.95), 0), m='black_plastic'))
    det.append(tube([(0.40, Y(5.2), ZT), (0.40, Y(5.25), ZT + 0.12), (0.40, Y(5.45), ZT + 0.16)], 0.004, 6, 'black_satin'))
    # roof seams (painted, Body)
    for x in (-0.70, -0.25, 0.25, 0.70):
        body.append(box(x - 0.012, x + 0.012, Y(5.0), Y(10.05), ZT - 0.002, ZT + 0.004, 'paint'))
    return det, body


def build():
    emit(join(ac_unit()), 'ac_unit', 'Details', td=0.6, sharp=40, recalc=True, bevel=0.0)
    d, b = hatches_and_bits()
    emit(join(d), 'roof_bits', 'Details', td=0.9, sharp=40, recalc=True)
    emit(join(b), 'roof_seams', 'Body', td=1.0, sharp=40, recalc=True)
