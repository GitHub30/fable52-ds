"""Chassis of the 4 t truck: ladder frame, front I-beam axle, rear axle with differential, leaf springs, steering,
engine / gearbox, propshaft, fuel tank, battery box, air tanks, exhaust (DPD), spare wheel, cab underside, arch liners."""
import math, numpy as np
from lib import *
import wheels as WH
import cab as C

PI = math.pi
FX = 0.430                 # outer face of the frame web
FZ0, FZ1 = 0.705, 0.905    # frame bottom / top
G2 = 'Details2'
FS, RS = WH.FRONT_S, WH.REAR_S
XSP = 0.385                # spring centre line (under the rails)


def bolt_row(pts, axis='x', r=0.009, h=0.007, m='chassis'):
    return join([cyl(r, h, 6, axis, p, m=m) for p in pts])


def frame():
    out = []
    y0, y1 = Y(0.28), Y(8.155)
    prof = [(FX, FZ0), (FX, FZ1), (FX - 0.075, FZ1), (FX - 0.075, FZ1 - 0.007), (FX - 0.007, FZ1 - 0.007), (FX - 0.007, FZ0 + 0.007),
            (FX - 0.075, FZ0 + 0.007), (FX - 0.075, FZ0)]
    rail = prism(prof, y0, y1, 'chassis', plane='xz')
    out.append(rail); out.append(rail.mirror())
    for s in (0.40, 1.95, 2.95, 3.95, 4.85, 6.15, 7.05, 8.10):
        y = Y(s)
        out.append(box(-(FX - 0.007), FX - 0.007, y - 0.04, y + 0.04, 0.75, 0.86, 'chassis'))
        for sx in (-1, 1):
            out.append(box(sx * (FX - 0.085), sx * (FX - 0.007), y - 0.10, y + 0.10, FZ1 - 0.016, FZ1 - 0.007, 'chassis'))
            out.append(box(sx * (FX - 0.085), sx * (FX - 0.007), y - 0.10, y + 0.10, FZ0 + 0.007, FZ0 + 0.016, 'chassis'))
    pts = []
    for s in np.arange(0.5, 8.1, 0.33):
        for z in (0.76, 0.85):
            pts.append((FX, Y(s), z))
    b = bolt_row(pts, 'x')
    out.append(b); out.append(b.mirror())
    for sx in (-1, 1):
        out.append(tube(arc_pts((sx * 0.30, Y(0.20), 0.43), 0.045, 90, 270, 6, 'yz'), 0.013, 6, 'chassis'))
        out.append(box(sx * 0.27, sx * 0.33, Y(0.24), Y(0.42), 0.40, 0.72, 'chassis'))
    return join(out)


def leaf_pack(xc, s0, s1, z_end, z_mid, n=5, w=0.07, m='chassis', t=0.012):
    out = []
    L = s1 - s0
    for k in range(n):
        frac = 1.0 - 0.17 * k
        path = []
        for i in range(13):
            tt = -1 + 2 * i / 12
            s = (s0 + s1) / 2 + tt * frac * L / 2
            z = z_mid - k * (t + 0.002) + (z_end - z_mid) * (tt * frac) ** 2
            path.append((xc, Y(s), z))
        prof = [(-w / 2, -t / 2), (w / 2, -t / 2), (w / 2, t / 2), (-w / 2, t / 2)]
        out.append(sweep(prof, path, m))
    for s in (s0, s1):
        out.append(cyl(0.024, w, 10, 'x', (xc - w / 2, Y(s), z_end), m=m))
    out.append(cbox(xc, Y((s0 + s1) / 2), z_mid + 0.012, w + 0.02, 0.12, 0.03, m))
    for dy in (-0.05, 0.05):
        for dx in (-w / 2 - 0.012, w / 2 + 0.012):
            out.append(cyl(0.009, 0.16, 6, 'z', (xc + dx, Y((s0 + s1) / 2) + dy, z_mid - n * 0.014 - 0.06), m='zinc'))
    return join(out)


def hanger(xc, s, z_end):
    return prism([(Y(s) - 0.06, FZ0 + 0.02), (Y(s) + 0.06, FZ0 + 0.02), (Y(s) + 0.035, z_end - 0.03), (Y(s) - 0.035, z_end - 0.03)],
                 xc - 0.045, xc + 0.045, 'chassis', plane='yz')


def front_axle():
    out = []
    yc = Y(FS)
    kp = 0.735
    path = [(-kp, yc, 0.41), (-0.58, yc, 0.41), (-0.46, yc, 0.36), (0.46, yc, 0.36), (0.58, yc, 0.41), (kp, yc, 0.41)]
    prof = [(-0.040, -0.045), (0.040, -0.045), (0.040, -0.030), (0.012, -0.025), (0.012, 0.025), (0.040, 0.030), (0.040, 0.045), (-0.040, 0.045),
            (-0.040, 0.030), (-0.012, 0.025), (-0.012, -0.025), (-0.040, -0.030)]
    out.append(sweep(prof, fillet_path(path, 0.06, 3), 'chassis', up=(0, 0, 1)))
    for sx in (-1, 1):
        out.append(cyl(0.038, 0.20, 10, 'z', (sx * kp, yc, 0.31), m='chassis'))
        out.append(cyl(0.050, 0.10, 12, 'x', (sx * kp if sx > 0 else sx * kp - 0.10, yc, 0.41), m='chassis'))
        bp = sx * (WH.FRONT_X - 0.21)
        out.append(cyl(0.180, 0.010, 24, 'x', (bp if sx > 0 else bp - 0.010, yc, 0.41), m='steel_dark'))
        out.append(cyl(0.050, 0.085, 10, (0, 0.3, 1), (sx * 0.66, yc + 0.13, 0.42), m='chassis'))
        out.append(box(sx * 0.64, sx * 0.735, yc + 0.03, yc + 0.22, 0.33, 0.36, 'chassis'))
        out.append(tube([(sx * 0.40, yc - 0.13, 0.40), (sx * 0.38, yc - 0.15, 0.86)], 0.024, 8, 'black_satin'))
        out.append(tube([(sx * 0.40, yc - 0.13, 0.40), (sx * 0.39, yc - 0.14, 0.64)], 0.032, 8, 'black_satin'))
        out.append(leaf_pack(sx * XSP, 0.52, 1.78, 0.630, 0.505, 5))
        for s in (0.52, 1.78):
            out.append(hanger(sx * XSP, s, 0.63))
        out.append(cbox(sx * XSP, yc, 0.42, 0.11, 0.16, 0.05, 'chassis'))
    out.append(tube([(-0.70, yc + 0.21, 0.345), (0.70, yc + 0.21, 0.345)], 0.018, 8, 'chassis'))
    out.append(tube([(-0.70, yc + 0.10, 0.36), (-0.50, Y(0.62), 0.58)], 0.016, 8, 'chassis'))
    out.append(cbox(-0.50, Y(0.58), 0.66, 0.13, 0.16, 0.18, 'chassis'))
    out.append(tube([(-0.46, Y(0.58), 0.72), (-0.52, Y(0.62), 0.98)], 0.022, 8, 'chassis'))
    return join(out)


def engine():
    out = []
    out.append(box(-0.56, 0.56, Y(0.205), Y(0.285), 0.62, 1.26, 'black_satin'))
    out.append(box(-0.52, 0.52, Y(0.198), Y(0.205), 0.66, 1.22, 'alu_cast'))
    out.append(lathe([(0.0, 0), (0.33, 0), (0.33, 0.08), (0.0, 0.08)], 20, 'y', (0, Y(0.29), 0.94), m='black_plastic'))
    out.append(box(-0.25, 0.25, Y(0.45), Y(1.50), 0.56, 1.00, 'alu_cast'))
    out.append(box(-0.20, 0.20, Y(0.50), Y(1.45), 1.00, 1.06, 'black_satin'))
    out.append(box(-0.20, 0.20, Y(0.55), Y(1.35), 0.40, 0.56, 'chassis'))
    out.append(box(0.25, 0.36, Y(0.60), Y(1.30), 0.72, 0.92, 'alu_cast'))
    out.append(lathe([(0.0, 0), (0.26, 0), (0.28, 0.05), (0.25, 0.18), (0.18, 0.26), (0.17, 0.75), (0.12, 0.82), (0.07, 0.85), (0.0, 0.85)], 16, 'y', (0, Y(1.50), 0.72), m='alu_cast'))
    for i in range(5):
        out.append(box(-0.175, 0.175, Y(1.82 + i * 0.09), Y(1.845 + i * 0.09), 0.58, 0.88, 'alu_cast'))
    for sx in (-1, 1):
        out.append(box(sx * 0.25, sx * (FX - 0.075), Y(0.70) - 0.05, Y(0.70) + 0.05, 0.74, 0.80, 'chassis'))
        out.append(box(sx * 0.20, sx * (FX - 0.075), Y(1.62) - 0.05, Y(1.62) + 0.05, 0.74, 0.80, 'chassis'))
    return join(out)


def driveline():
    out = []
    p0 = (0.0, Y(2.37), 0.72); p1 = (0.0, Y(3.95), 0.66); p2 = (0.0, Y(RS - 0.30), 0.50)
    out.append(tube([p0, p1], 0.045, 12, 'chassis'))
    out.append(tube([p1, p2], 0.045, 12, 'chassis'))
    for p, d in ((p0, (0, 1, -0.04)), (p1, (0, 1, -0.04)), (p2, (0, 1, -0.13))):
        out.append(cyl(0.060, 0.08, 12, d, (p[0], p[1] - 0.04, p[2]), m='steel_dark'))
    out.append(box(-0.30, 0.30, Y(3.95) - 0.03, Y(3.95) + 0.03, 0.66, FZ0 + 0.02, 'chassis'))
    out.append(cyl(0.075, 0.06, 12, 'y', (0, Y(3.95) - 0.03, 0.66), m='rubber'))
    return join(out)


def rear_axle():
    out = []
    yc = Y(RS)
    out.append(tube([(-0.70, yc, 0.41), (0.70, yc, 0.41)], 0.058, 14, 'chassis'))
    prof = [(0.0, -0.16), (0.10, -0.16), (0.17, -0.11), (0.195, -0.03), (0.195, 0.03), (0.17, 0.08), (0.12, 0.11), (0.075, 0.25), (0.062, 0.30), (0.0, 0.30)]
    out.append(lathe(prof, 18, '-y', (0.03, yc, 0.41), m='chassis'))
    out.append(lathe([(0.0, 0.0), (0.16, 0.0), (0.14, 0.07), (0.06, 0.10), (0.0, 0.105)], 16, 'y', (0.03, yc + 0.155, 0.41), m='chassis'))
    for sx in (-1, 1):
        out.append(cyl(0.175, 0.010, 24, 'x', (sx * 0.64 if sx > 0 else sx * 0.64 - 0.01, yc, 0.41), m='steel_dark'))
        out.append(cyl(0.065, 0.10, 12, 'y', (sx * 0.52, yc - 0.20, 0.47), m='chassis'))
        out.append(tube([(sx * 0.52, yc - 0.10, 0.47), (sx * 0.56, yc - 0.02, 0.44)], 0.012, 6, 'zinc'))
        out.append(cbox(sx * XSP, yc, 0.485, 0.11, 0.17, 0.05, 'chassis'))
        out.append(leaf_pack(sx * XSP, 4.85, 6.15, 0.640, 0.540, 7, w=0.075, t=0.013))
        out.append(leaf_pack(sx * XSP, 5.10, 5.90, 0.640, 0.625, 3, w=0.07, t=0.011))
        for s in (4.85, 6.15):
            out.append(hanger(sx * XSP, s, 0.64))
        out.append(cbox(sx * XSP, Y(5.50), FZ0 - 0.03, 0.10, 0.10, 0.06, 'rubber'))
        out.append(tube([(sx * 0.45, yc + 0.12, 0.40), (sx * 0.45, yc + 0.20, 0.86)], 0.022, 8, 'black_satin'))
    return join(out)


def fuel_tank():
    """Steel fuel tank (left, 100 l) with straps and filler cap."""
    s0, s1 = 2.08, 2.92
    prof = rrect(0.50, 0.44, 0.07, 5, cx=0.79, cy=0.695)
    out = [prism(prof, Y(s0), Y(s1), 'steel_dark', plane='xz')]
    for s in (s0 + 0.18, s1 - 0.18):
        out.append(prism(rrect(0.512, 0.452, 0.076, 5, cx=0.79, cy=0.695), Y(s) - 0.025, Y(s) + 0.025, 'black_satin', plane='xz',
                         holes=[rrect(0.498, 0.438, 0.068, 5, cx=0.79, cy=0.695)]))
        out.append(box(FX, 0.545, Y(s) - 0.035, Y(s) + 0.035, 0.78, 0.92, 'chassis'))
    for s in (s0 + 0.01, s1 - 0.01):
        out.append(prism(rrect(0.506, 0.446, 0.072, 5, cx=0.79, cy=0.695), Y(s) - 0.005, Y(s) + 0.005, 'steel_dark', plane='xz',
                         holes=[rrect(0.48, 0.42, 0.06, 5, cx=0.79, cy=0.695)]))
    out.append(cyl(0.048, 0.03, 14, (0.6, 0, 0.8), (0.98, Y(s0 + 0.30), 0.895), m='black_plastic'))
    out.append(cyl(0.040, 0.025, 12, (0.6, 0, 0.8), (0.995, Y(s0 + 0.30), 0.915), m='alu_cast'))
    return join(out)


def battery_box():
    s0, s1 = 3.08, 3.66
    xo, xi = -1.02, -0.47
    out = [box(xo, xi, Y(s0), Y(s1), 0.50, 0.53, 'chassis')]
    for i in range(2):
        yb = Y(s0 + 0.04 + i * 0.27)
        out.append(box(xo + 0.04, xi - 0.04, yb, yb + 0.24, 0.53, 0.76, 'black_plastic'))
        out.append(box(xo + 0.04, xi - 0.04, yb, yb + 0.24, 0.76, 0.785, 'dark_grey'))
        for k in range(2):
            out.append(cyl(0.011, 0.022, 8, 'z', (xo + 0.10 + k * 0.33, yb + 0.05, 0.785), m='zinc'))
    out.append(box(xo - 0.008, xi, Y(s0) - 0.008, Y(s1) + 0.008, 0.79, 0.86, 'chassis'))
    out.append(box(xo - 0.012, xo - 0.004, Y(s0) + 0.02, Y(s1) - 0.02, 0.50, 0.86, 'chassis'))
    out.append(cbox(xo - 0.016, Y((s0 + s1) / 2), 0.80, 0.012, 0.08, 0.04, 'stainless'))
    for s in (s0 + 0.08, s1 - 0.08):
        out.append(box(xi, -FX, Y(s) - 0.03, Y(s) + 0.03, 0.78, 0.90, 'chassis'))
    return join(out)


def air_tank(x, s0, length, z, r=0.10):
    out = [lathe([(0.0, 0.0), (r * 0.6, 0.010), (r * 0.92, 0.035), (r, 0.07), (r, length - 0.07), (r * 0.92, length - 0.035), (r * 0.6, length - 0.010), (0.0, length)],
                 14, 'y', (x, Y(s0), z), m='black_satin')]
    for f in (0.2, 0.8):
        out.append(cyl(r + 0.005, 0.03, 14, 'y', (x, Y(s0) + length * f, z), m='chassis'))
    out.append(cyl(0.010, 0.025, 6, 'z', (x, Y(s0) + length * 0.5, z - r - 0.022), m='zinc'))
    return join(out)


def exhaust():
    """DPD/muffler canister (right) with heat shield, pipes and the down-turned tail pipe ahead of the rear wheels."""
    s0, s1 = 2.08, 2.98
    out = []
    xc, zc, r = -0.74, 0.66, 0.175
    out.append(lathe([(0.0, 0.0), (r * 0.7, 0.01), (r, 0.05), (r, s1 - s0 - 0.05), (r * 0.7, s1 - s0 - 0.01), (0.0, s1 - s0)], 18, 'y', (xc, Y(s0), zc), m='heatshield'))
    out.append(lathe([(r + 0.025, 0.06), (r + 0.025, s1 - s0 - 0.06)], 18, 'y', (xc, Y(s0), zc), m='alu_cast', arc=180, start=90))
    for s in (s0 + 0.15, s1 - 0.15):
        out.append(cyl(r + 0.03, 0.03, 18, 'y', (xc, Y(s) - 0.015, zc), m='steel_dark', cap=False))
        out.append(box(-FX, xc + 0.05, Y(s) - 0.03, Y(s) + 0.03, zc + r - 0.02, FZ1 - 0.02, 'chassis'))
    out.append(tube(fillet_path([(-0.22, Y(1.40), 0.62), (-0.40, Y(1.70), 0.60), (-0.62, Y(1.95), 0.64), (xc, Y(s0 + 0.02), 0.66)], 0.12, 4), 0.045, 10, 'heatshield'))
    out.append(tube(fillet_path([(xc, Y(s1), zc), (xc, Y(s1 + 0.20), zc), (-0.62, Y(3.40), 0.60), (-0.62, Y(4.45), 0.58), (-0.70, Y(4.62), 0.46), (-0.80, Y(4.66), 0.36)], 0.10, 5),
                    0.040, 12, 'steel'))
    out.append(box(-0.66, -0.58, Y(3.9) - 0.02, Y(3.9) + 0.02, 0.58, FZ0, 'chassis'))
    return join(out)


def tool_box():
    s0, s1 = 3.76, 4.36
    xo, xi = -1.03, -0.50
    out = [box(xo, xi, Y(s0), Y(s1), 0.52, 0.84, 'chassis')]
    out.append(box(xo - 0.010, xo, Y(s0) + 0.02, Y(s1) - 0.02, 0.54, 0.82, 'black_satin'))
    out.append(cbox(xo - 0.016, Y((s0 + s1) / 2), 0.77, 0.012, 0.10, 0.03, 'stainless'))
    for s in (s0 + 0.08, s1 - 0.08):
        out.append(box(xi, -FX, Y(s) - 0.03, Y(s) + 0.03, 0.80, 0.90, 'chassis'))
    return join(out)


def spare_wheel():
    """Spare wheel hanging under the rear overhang (low detail, Details2) with its carrier."""
    out = []
    tyre_p = [(0.12, 0.225), (0.115, 0.30), (0.11, 0.37), (0.09, 0.405), (0.06, 0.41), (-0.06, 0.41), (-0.09, 0.405), (-0.11, 0.37), (-0.115, 0.30), (-0.12, 0.225)]
    zc = 0.47
    c = (0.0, Y(7.05), zc)
    out.append(lathe([(r, z) for z, r in tyre_p], 36, 'z', c, m='tyre'))
    out.append(lathe([(0.225, 0.08), (0.20, 0.0), (0.14, -0.04), (0.0, -0.04)], 24, 'z', c, m='wheel_silver'))
    out.append(lathe([(0.225, -0.08), (0.20, -0.07)], 24, 'z', c, m='wheel_silver'))
    for sx in (-1, 1):
        out.append(box(sx * 0.30, sx * 0.34, Y(6.70), Y(7.40), 0.36, 0.39, 'chassis'))
        for s in (6.70, 7.40):
            out.append(box(sx * 0.30, sx * 0.34, Y(s) - 0.02, Y(s) + 0.02, 0.36, FZ0, 'chassis'))
    out.append(box(-0.34, 0.34, Y(6.70) - 0.02, Y(6.70) + 0.02, 0.36, 0.39, 'chassis'))
    out.append(box(-0.34, 0.34, Y(7.40) - 0.02, Y(7.40) + 0.02, 0.36, 0.39, 'chassis'))
    out.append(cyl(0.04, 0.10, 10, 'x', (0.30, Y(7.05), 0.80), m='chassis'))
    return join(out)


def cab_underside():
    out = []
    out.append(box(-0.98, 0.98, Y(0.26), Y(1.745), 0.975, 0.995, 'black_satin'))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.62, sx * 1.07))
        out.append(box(x0, x1, Y(1.62), Y(1.745), 0.78, 0.995, 'black_satin'))
    for sx in (-1, 1):
        out.append(box(sx * 0.40, sx * 0.50, Y(0.32), Y(0.44), 0.76, 0.975, 'chassis'))
        out.append(cyl(0.025, 0.12, 8, 'x', (sx * 0.38 if sx > 0 else sx * 0.38 - 0.12, Y(0.38), 0.80), m='chassis'))
        out.append(box(sx * 0.40, sx * 0.50, Y(1.62), Y(1.72), FZ1, 0.975, 'chassis'))
        out.append(cyl(0.035, 0.05, 10, 'z', (sx * 0.45, Y(1.67), 0.93), m='rubber'))
    return join(out)


def arch_liner():
    """Front wheel house (left): curved roof over the tyre from the side skin to the engine side wall."""
    yc = Y(FS)
    r = C.R_ARCH - 0.015
    pts = []
    for ph in np.linspace(180 - C.arch_ph(r, 0.70), C.arch_ph(r, 0.79), 22):
        pts.append((yc + r * math.cos(math.radians(ph)), C.WHEEL_Z + r * math.sin(math.radians(ph))))
    v = []; f = []
    x_out, x_in = 1.095, 0.565
    for (y, z) in pts:
        v.append((x_out, y, z)); v.append((x_in, y, z))
    for i in range(len(pts) - 1):
        f.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    out = [orient_from(Geo(v, f, ['black_satin'] * len(f)), np.array([0.8, yc, C.WHEEL_Z]), outward=False)]
    wall = [(p[0], p[1]) for p in pts] + [(pts[-1][0], 0.995), (pts[0][0], 0.995)]
    out.append(prism(wall, x_in - 0.015, x_in, 'black_satin', plane='yz'))
    return join(out)


def build():
    emit(frame(), 'frame', G2, td=0.45, sharp=30)
    emit(front_axle(), 'front_axle', G2, td=0.5)
    emit(engine(), 'engine', G2, td=0.35)
    emit(driveline(), 'driveline', G2, td=0.5)
    emit(rear_axle(), 'rear_axle', G2, td=0.5)
    emit(fuel_tank(), 'fuel_tank', G2, td=0.9, sharp=50)
    emit(battery_box(), 'battery_box', G2, td=0.8, bevel=0.004)
    t1 = emit(air_tank(0.70, 3.02, 0.80, 0.62), 'air_tank', G2, td=0.7)
    dup(t1, T(-0.02, 0.0, 0.215))
    emit(exhaust(), 'exhaust', G2, td=0.7, sharp=50)
    emit(tool_box(), 'tool_box', G2, td=0.7, bevel=0.005)
    dry = cyl(0.065, 0.20, 12, 'z', (-0.56, Y(4.62), 0.62), m='alu_cast', bevel=0.01) + cbox(-0.52, Y(4.62), 0.84, 0.12, 0.12, 0.05, 'chassis')
    emit(dry, 'air_dryer', G2, td=0.6)
    emit(spare_wheel(), 'spare_wheel', G2, td=0.5)
    emit(cab_underside(), 'cab_underside', G2, td=0.4)
    emit_lr(arch_liner(), 'arch_liner', G2, td=0.3, sharp=60, recalc=False)
