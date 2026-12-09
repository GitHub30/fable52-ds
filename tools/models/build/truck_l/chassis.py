"""Chassis: frame, axles, suspension, driveline, tanks, guards, rear end."""
import math, numpy as np
from lib import *
import wheels as WH

PI = math.pi
FX = 0.425            # frame web outer face
FZ0, FZ1 = 0.72, 1.02  # frame bottom / top
G2 = 'Details2'


def bolt_row(pts, axis='x', r=0.011, h=0.008, m='chassis'):
    return join([cyl(r, h, 6, axis, p, m=m) for p in pts])


def rounded_box(x0, x1, y0, y1, z0, z1, r, m, seg=3):
    """Box with rounded edges along all axes (via bevel at emit) - returns Geo, bevel done by caller."""
    return box(x0, x1, y0, y1, z0, z1, m)


def frame():
    out = []
    y0, y1 = Y(0.42), Y(11.74)
    prof = [(FX, FZ0), (FX, FZ1), (FX - 0.090, FZ1), (FX - 0.090, FZ1 - 0.008), (FX - 0.008, FZ1 - 0.008), (FX - 0.008, FZ0 + 0.008),
            (FX - 0.090, FZ0 + 0.008), (FX - 0.090, FZ0)]
    rail = prism(prof, y0, y1, 'chassis', plane='xz')
    out.append(rail); out.append(rail.mirror())
    # crossmembers
    for s in (0.52, 2.35, 3.65, 5.05, 6.45, 7.28, 8.60, 9.92, 11.0, 11.68):
        y = Y(s)
        out.append(box(-(FX - 0.008), FX - 0.008, y - 0.045, y + 0.045, 0.80, 0.955, 'chassis'))
        for sx in (-1, 1):
            out.append(box(sx * (FX - 0.10), sx * (FX - 0.008), y - 0.11, y + 0.11, FZ1 - 0.018, FZ1 - 0.008, 'chassis'))
            out.append(box(sx * (FX - 0.10), sx * (FX - 0.008), y - 0.11, y + 0.11, FZ0 + 0.008, FZ0 + 0.018, 'chassis'))
    # bolt/rivet rows on the web
    pts = []
    for s in np.arange(0.7, 11.6, 0.36):
        for z in (0.80, 0.94):
            pts.append((FX, Y(s), z))
    b = bolt_row(pts, 'x')
    out.append(b); out.append(b.mirror())
    return join(out)


def leaf_pack(xc, s0, s1, z_end, z_mid, n=4, w=0.09, m='chassis'):
    """Leaf spring pack between hangers at s0, s1 (eyes at z_end) with the centre at z_mid."""
    out = []
    L = s1 - s0
    for k in range(n):
        frac = 1.0 - 0.22 * k
        path = []
        for i in range(11):
            t = -1 + 2 * i / 10
            s = (s0 + s1) / 2 + t * frac * L / 2
            z = z_mid - k * 0.016 + (z_end - z_mid) * (t * frac) ** 2
            path.append((xc, Y(s), z))
        prof = [(-w / 2, -0.007), (w / 2, -0.007), (w / 2, 0.007), (-w / 2, 0.007)]
        out.append(sweep(prof, path, m))
    # eyes
    for s in (s0, s1):
        out.append(cyl(0.028, w, 10, 'x', (xc - w / 2, Y(s), z_end), m=m))
    # u-bolt plate
    out.append(cbox(xc, Y((s0 + s1) / 2), z_mid - 0.02, w + 0.03, 0.16, 0.10, m))
    return join(out)


def front_axle():
    out = []
    yc = Y(WH.FRONT_S)
    path = [(-0.90, yc, 0.50), (-0.66, yc, 0.50), (-0.52, yc, 0.405), (0.52, yc, 0.405), (0.66, yc, 0.50), (0.90, yc, 0.50)]
    prof = [(-0.05, -0.055), (0.05, -0.055), (0.05, -0.035), (0.016, -0.030), (0.016, 0.030), (0.05, 0.035), (0.05, 0.055), (-0.05, 0.055),
            (-0.05, 0.035), (-0.016, 0.030), (-0.016, -0.030), (-0.05, -0.035)]
    out.append(sweep(prof, path, 'chassis', up=(0, 0, 1)))
    for sx in (-1, 1):
        # king pin / knuckle and hub carrier, brake backplate
        out.append(cyl(0.045, 0.24, 10, 'z', (sx * 0.90, yc, 0.38), m='chassis'))
        out.append(cyl(0.06, 0.12, 12, 'x', (sx * 0.90 if sx > 0 else sx * 0.90 - 0.12, yc, 0.50), m='chassis'))
        out.append(cyl(0.225, 0.012, 20, 'x', (sx * 0.905 - (0.012 if sx < 0 else 0), yc, 0.50), m='steel_dark'))
        # brake chamber
        out.append(cyl(0.075, 0.11, 12, 'z', (sx * 0.80, yc + 0.17, 0.52), m='chassis'))
        # steering arm + tie rod end
        out.append(box(sx * 0.80, sx * 0.90, yc + 0.03, yc + 0.26, 0.37, 0.40, 'chassis'))
        # shock absorber
        out.append(tube([(sx * 0.50, yc - 0.16, 0.47), (sx * 0.46, yc - 0.20, 0.98)], 0.032, 8, 'black_satin'))
        out.append(tube([(sx * 0.50, yc - 0.16, 0.47), (sx * 0.478, yc - 0.182, 0.74)], 0.042, 8, 'yellow_plastic'))
        # leaf spring
        out.append(leaf_pack(sx * 0.445, 0.62, 2.20, 0.71, 0.585, 4))
        for s in (0.62, 2.20):
            out.append(box(sx * 0.39, sx * 0.50, Y(s) - 0.05, Y(s) + 0.05, 0.70, 0.80, 'chassis'))
    out.append(tube([(-0.83, yc + 0.25, 0.385), (0.83, yc + 0.25, 0.385)], 0.022, 8, 'chassis'))   # tie rod
    out.append(tube([(-0.80, yc + 0.10, 0.44), (-0.62, Y(0.75), 0.62)], 0.02, 8, 'chassis'))         # drag link
    out.append(cbox(-0.60, Y(0.72), 0.70, 0.16, 0.20, 0.22, 'chassis'))                               # steering box
    # stabiliser bar
    out.append(tube(fillet_path([(-0.44, Y(1.05), 0.52), (-0.44, yc - 0.12, 0.40), (0.44, yc - 0.12, 0.40), (0.44, Y(1.05), 0.52)], 0.05, 4), 0.018, 8, 'chassis'))
    return join(out)


def powertrain():
    out = []
    # radiator / intercooler pack (seen through the grille)
    out.append(box(-0.62, 0.62, Y(0.20), Y(0.32), 0.52, 1.50, 'black_satin'))
    out.append(box(-0.56, 0.56, Y(0.19), Y(0.20), 0.60, 1.45, 'alu_cast'))
    out.append(lathe([(0.0, 0), (0.42, 0), (0.42, 0.10), (0.0, 0.10)], 20, 'y', (0, Y(0.33), 1.0), m='black_plastic'))
    # engine block, sump, gearbox
    out.append(box(-0.30, 0.30, Y(0.55), Y(1.85), 0.58, 1.22, 'alu_cast'))
    out.append(box(-0.34, 0.34, Y(0.62), Y(1.75), 1.02, 1.30, 'steel_dark'))
    out.append(box(-0.24, 0.24, Y(0.70), Y(1.70), 0.36, 0.58, 'chassis'))
    out.append(lathe([(0.0, 0), (0.30, 0), (0.33, 0.06), (0.30, 0.22), (0.22, 0.32), (0.22, 0.95), (0.17, 1.02), (0.10, 1.05), (0.0, 1.05)], 14, 'y', (0, Y(1.85), 0.70), m='alu_cast'))
    for i in range(6):
        out.append(box(-0.235, 0.235, Y(2.22 + i * 0.1), Y(2.25 + i * 0.1), 0.47, 0.93, 'alu_cast'))
    # prop shafts
    out.append(tube([(0, Y(2.92), 0.70), (0, Y(5.02), 0.80)], 0.055, 12, 'chassis'))
    out.append(cyl(0.085, 0.10, 12, 'y', (0, Y(4.97), 0.80), m='chassis'))
    out.append(tube([(0, Y(5.08), 0.80), (0, Y(WH.R1_S - 0.42), 0.56)], 0.055, 12, 'chassis'))
    for s, z in ((2.92, 0.70), (WH.R1_S - 0.42, 0.56)):
        out.append(cyl(0.075, 0.10, 10, 'y', (0, Y(s) - 0.05, z), m='chassis'))
    out.append(tube([(0, Y(WH.R1_S + 0.36), 0.60), (0, Y(WH.R2_S - 0.36), 0.60)], 0.045, 10, 'chassis'))
    # air cleaner (left, behind the cab) with intake snorkel
    out.append(cyl(0.19, 0.50, 16, 'z', (0.66, Y(2.10), 1.12), m='black_plastic', bevel=0.02))
    out.append(tube(fillet_path([(0.66, Y(2.10), 1.62), (0.66, Y(2.10), 1.80), (0.86, Y(2.10), 1.95), (0.86, Y(2.10), 2.60)], 0.08, 4), 0.07, 10, 'black_plastic'))
    out.append(box(0.74, 0.98, Y(2.03), Y(2.17), 2.60, 3.05, 'black_plastic'))
    return join(out)


def rear_axles():
    out = []
    for s in (WH.R1_S, WH.R2_S):
        yc = Y(s)
        out.append(tube([(-0.84, yc, 0.50), (0.84, yc, 0.50)], 0.066, 14, 'chassis'))
        # banjo housing
        prof = [(0.0, -0.20), (0.12, -0.20), (0.21, -0.14), (0.245, -0.04), (0.245, 0.04), (0.21, 0.10), (0.14, 0.13), (0.09, 0.30), (0.075, 0.36), (0.0, 0.36)]
        g = lathe(prof, 18, '-y', (0.04, yc, 0.50), m='chassis')
        out.append(g)
        g2 = lathe([(0.0, 0.0), (0.20, 0.0), (0.17, 0.09), (0.08, 0.13), (0.0, 0.135)], 16, 'y', (0.04, yc + 0.195, 0.50), m='chassis')
        out.append(g2)
        for sx in (-1, 1):
            out.append(cyl(0.08, 0.13, 12, 'y', (sx * 0.60, yc - 0.27, 0.56), m='chassis'))      # brake chamber
            out.append(cyl(0.075, 0.10, 12, 'y', (sx * 0.60, yc - 0.38, 0.56), m='steel_dark'))
            out.append(cbox(sx * 0.49, yc, 0.585, 0.13, 0.16, 0.05, 'chassis'))                    # spring seat
    # trunnion suspension
    ym = Y((WH.R1_S + WH.R2_S) / 2)
    out.append(tube([(-0.62, ym, 0.66), (0.62, ym, 0.66)], 0.055, 12, 'chassis'))
    for sx in (-1, 1):
        xc = sx * 0.49
        # inverted leaf pack resting on both axles
        for k in range(6):
            frac = 1.0 - 0.13 * k
            path = []
            for i in range(9):
                t = -1 + 2 * i / 8
                sy = ym + t * frac * 0.66
                z = 0.615 + k * 0.017 + 0.03 * (1 - (t * frac) ** 2)
                path.append((xc, sy, z))
            out.append(sweep([(-0.05, -0.008), (0.05, -0.008), (0.05, 0.008), (-0.05, 0.008)], path, 'chassis'))
        out.append(cbox(xc, ym, 0.70, 0.16, 0.22, 0.20, 'chassis'))
        # trunnion bracket to the frame
        out.append(prism([(Y(8.60) - 0.24, FZ1 - 0.02), (Y(8.60) + 0.24, FZ1 - 0.02), (Y(8.60) + 0.11, 0.60), (Y(8.60) - 0.11, 0.60)],
                         sx * (FX + 0.002) if sx > 0 else sx * (FX + 0.002) - 0.03, sx * (FX + 0.002) + (0.03 if sx > 0 else 0), 'chassis', plane='yz'))
        # torque rods (lower)
        for s in (WH.R1_S, WH.R2_S):
            out.append(tube([(sx * 0.36, ym, 0.52), (sx * 0.36, Y(s), 0.42)], 0.026, 8, 'chassis'))
        # shock/stopper
        for s in (WH.R1_S, WH.R2_S):
            out.append(cbox(sx * 0.47, Y(s), 0.70, 0.08, 0.10, 0.06, 'rubber'))
    # upper V rods
    for s in (WH.R1_S, WH.R2_S):
        for sx in (-1, 1):
            out.append(tube([(sx * 0.33, ym, 0.90), (0.04, Y(s), 0.76)], 0.026, 8, 'chassis'))
    return join(out)


def side_guard(s0=2.42, s1=7.24):
    """Three aluminium rails with stays (left side; mirrored by caller)."""
    out = []
    y0, y1 = Y(s0), Y(s1)
    for zc in (0.405, 0.575, 0.745):
        h = 0.075; t = 0.032
        prof = rrect(t, h, 0.008, 2)
        g = sweep(prof, [(1.212, y0 + 0.04, zc), (1.212, y1 - 0.04, zc)], 'alu', up=(0, 0, 1))
        out.append(g)
        for yy, a0 in ((y0 + 0.04, 270), (y1 - 0.04, 90)):
            cap = lathe([(0.0, -t / 2), (h / 2 - 0.006, -t / 2), (h / 2, -t / 2 + 0.006), (h / 2, t / 2 - 0.006), (h / 2 - 0.006, t / 2), (0.0, t / 2)], 6, 'x', (1.212, yy, zc), m='alu', arc=180, start=a0 - 90)
            out.append(cap)
    for s in (2.72, 4.22, 5.72, 7.0):
        out.append(box(1.165, 1.196, Y(s) - 0.035, Y(s) + 0.035, 0.36, 1.06, 'alu'))
        out.append(box(0.90, 1.196, Y(s) - 0.025, Y(s) + 0.025, 1.00, 1.06, 'alu'))
        for zc in (0.405, 0.575, 0.745):
            out.append(cyl(0.012, 0.006, 6, 'x', (1.228, Y(s), zc), m='stainless'))
    # round amber reflectors at both ends
    for s in (s0 + 0.16, s1 - 0.16):
        out.append(cyl(0.032, 0.012, 12, 'x', (1.228, Y(s), 0.49), m='amber_plastic'))
        out.append(cyl(0.038, 0.008, 12, 'x', (1.226, Y(s), 0.49), m='black_plastic'))
    return join(out)


def tank_fuel():
    """Aluminium fuel tank (left)."""
    s0, s1 = 3.22, 4.52
    prof = rrect(0.60, 0.56, 0.09, 5, cx=0.86, cy=0.675)
    body = prism(prof, Y(s0), Y(s1), 'alu', plane='xz')
    out = [body]
    for s in (s0 + 0.26, s1 - 0.26):
        strap = prism(rrect(0.612, 0.572, 0.096, 5, cx=0.86, cy=0.675), Y(s) - 0.03, Y(s) + 0.03, 'black_satin', plane='xz',
                      holes=[rrect(0.598, 0.558, 0.088, 5, cx=0.86, cy=0.675)])
        out.append(strap)
        out.append(box(FX, 0.60, Y(s) - 0.04, Y(s) + 0.04, 0.84, 0.98, 'chassis'))
        out.append(box(0.52, 0.60, Y(s) - 0.04, Y(s) + 0.04, 0.42, 0.98, 'chassis'))
    out.append(cyl(0.055, 0.035, 14, (0.5, 0, 0.87), (1.06, Y(s0 + 0.62), 0.935), m='black_plastic'))
    out.append(cyl(0.045, 0.03, 12, (0.5, 0, 0.87), (1.075, Y(s0 + 0.62), 0.96), m='alu_cast'))
    # end seams
    for s in (s0 + 0.012, s1 - 0.012):
        out.append(prism(rrect(0.606, 0.566, 0.093, 5, cx=0.86, cy=0.675), Y(s) - 0.006, Y(s) + 0.006, 'alu', plane='xz',
                         holes=[rrect(0.58, 0.54, 0.08, 5, cx=0.86, cy=0.675)]))
    return join(out)


def battery_box():
    s0, s1 = 4.80, 5.48
    out = [box(0.60, 1.16, Y(s0), Y(s1), 0.50, 0.55, 'chassis')]
    for s in (s0, s1 - 0.03):
        out.append(box(0.60, 1.16, Y(s), Y(s) + 0.03, 0.50, 0.93, 'chassis'))
    out.append(box(0.60, 0.63, Y(s0), Y(s1), 0.50, 0.93, 'chassis'))
    for i in range(2):
        yb = Y(s0 + 0.05 + i * 0.30)
        out.append(box(0.66, 1.12, yb, yb + 0.27, 0.55, 0.80, 'white_plastic'))
        out.append(box(0.66, 1.12, yb, yb + 0.27, 0.80, 0.83, 'dark_grey'))
        for k in range(2):
            out.append(cyl(0.012, 0.025, 8, 'z', (0.74 + k * 0.30, yb + 0.06, 0.83), m='zinc'))
        for k in range(6):
            out.append(cyl(0.012, 0.006, 6, 'z', (0.72 + k * 0.07, yb + 0.19, 0.83), m='yellow_plastic'))
    out.append(box(0.60, 1.165, Y(s0) - 0.005, Y(s1) + 0.005, 0.87, 0.94, 'black_plastic'))   # cover band
    out.append(box(FX, 0.60, Y(s0 + 0.1), Y(s0 + 0.18), 0.80, 0.95, 'chassis'))
    out.append(box(FX, 0.60, Y(s1 - 0.18), Y(s1 - 0.1), 0.80, 0.95, 'chassis'))
    return join(out)


def air_tank(x, s0, length, z, r=0.125):
    out = [lathe([(0.0, 0.0), (r * 0.6, 0.012), (r * 0.92, 0.04), (r, 0.085), (r, length - 0.085), (r * 0.92, length - 0.04), (r * 0.6, length - 0.012), (0.0, length)],
                 14, 'y', (x, Y(s0), z), m='black_satin')]
    for f in (0.22, 0.78):
        out.append(cyl(r + 0.006, 0.035, 14, 'y', (x, Y(s0) + length * f, z), m='chassis'))
    out.append(cyl(0.012, 0.03, 6, 'z', (x, Y(s0) + length * 0.5, z - r - 0.028), m='zinc'))
    return join(out)


def exhaust_box():
    """After-treatment box (DPD + SCR) with heat shield and tail pipe, right side."""
    s0, s1 = 2.46, 3.58
    out = []
    prof = rrect(0.62, 0.62, 0.07, 4, cx=-0.86, cy=0.70)
    out.append(prism(prof, Y(s0), Y(s1), 'heatshield', plane='xz'))
    # outer louvred heat shield panel
    out.append(box(-1.19, -1.175, Y(s0 + 0.06), Y(s1 - 0.06), 0.44, 0.96, 'alu_cast'))
    for i in range(9):
        z = 0.49 + i * 0.052
        out.append(box(-1.198, -1.188, Y(s0 + 0.12), Y(s1 - 0.12), z, z + 0.022, 'steel_dark'))
    for s in (s0 + 0.2, s1 - 0.2):
        out.append(prism(rrect(0.64, 0.64, 0.08, 4, cx=-0.86, cy=0.70), Y(s) - 0.02, Y(s) + 0.02, 'steel_dark', plane='xz',
                         holes=[rrect(0.615, 0.615, 0.068, 4, cx=-0.86, cy=0.70)]))
        out.append(box(-0.56, -FX, Y(s) - 0.04, Y(s) + 0.04, 0.84, 0.98, 'chassis'))
    # inlet pipe from the engine and tail pipe
    out.append(tube(fillet_path([(-0.30, Y(1.9), 0.62), (-0.52, Y(2.1), 0.62), (-0.72, Y(2.3), 0.70), (-0.80, Y(s0 + 0.02), 0.72)], 0.1, 4), 0.06, 10, 'heatshield'))
    out.append(tube(fillet_path([(-0.86, Y(s1 - 0.02), 0.56), (-0.86, Y(s1 + 0.16), 0.56), (-1.02, Y(s1 + 0.30), 0.44), (-1.14, Y(s1 + 0.40), 0.36)], 0.12, 5), 0.062, 12, 'steel'))
    out.append(cyl(0.012, 0.03, 6, 'z', (-0.80, Y(s0 + 0.3), 1.01), m='zinc'))
    out.append(cyl(0.012, 0.03, 6, 'z', (-0.92, Y(s1 - 0.3), 1.01), m='zinc'))
    return join(out)


def adblue_tank():
    s0, s1 = 3.86, 4.36
    out = [prism(rrect(0.50, 0.50, 0.08, 4, cx=-0.90, cy=0.68), Y(s0), Y(s1), 'black_plastic', plane='xz')]
    out.append(cyl(0.05, 0.05, 12, (-0.6, 0, 0.8), (-1.09, Y(s0 + 0.14), 0.90), m='blue_plastic'))
    for s in (s0 + 0.1, s1 - 0.1):
        out.append(prism(rrect(0.512, 0.512, 0.086, 4, cx=-0.90, cy=0.68), Y(s) - 0.02, Y(s) + 0.02, 'steel_dark', plane='xz',
                         holes=[rrect(0.498, 0.498, 0.078, 4, cx=-0.90, cy=0.68)]))
        out.append(box(-0.66, -FX, Y(s) - 0.03, Y(s) + 0.03, 0.84, 0.98, 'chassis'))
    return join(out)


def tool_box(x0, x1, s0, s1, z0, z1):
    out = [box(x0, x1, Y(s0), Y(s1), z0, z1, 'chassis')]
    xo = x1 if abs(x1) > abs(x0) else x0
    sg = 1 if xo > 0 else -1
    out.append(box(xo, xo + sg * 0.012, Y(s0) + 0.02, Y(s1) - 0.02, z0 + 0.02, z1 - 0.02, 'black_satin'))
    out.append(cbox(xo + sg * 0.018, Y((s0 + s1) / 2), z1 - 0.07, 0.012, 0.09, 0.03, 'stainless'))
    return join(out)


def tandem_fender(sc):
    """Aluminium eyebrow mudguard above one tandem wheel pair (left side)."""
    out = []
    path = [(0.95, Y(sc - 0.53), 0.955), (0.95, Y(sc - 0.47), 1.03), (0.95, Y(sc - 0.38), 1.066), (0.95, Y(sc + 0.38), 1.066), (0.95, Y(sc + 0.47), 1.03), (0.95, Y(sc + 0.53), 0.955)]
    prof = [(-0.29, 0.0), (0.29, 0.0), (0.29, 0.012), (-0.29, 0.012)]
    out.append(sweep(prof, path, 'alu', up=(1, 0, 0)))
    # outer lip
    lip = [(-0.008, -0.03), (0.008, -0.03), (0.008, 0.012), (-0.008, 0.012)]
    path2 = [(1.232, p[1], p[2]) for p in path]
    out.append(sweep(lip, path2, 'alu', up=(1, 0, 0)))
    return join(out)


def mud_flap(x0, x1, s, z0, z1, m='rubber_flap'):
    out = [box(x0, x1, Y(s) - 0.006, Y(s) + 0.006, z0, z1, m)]
    out.append(box(x0, x1, Y(s) - 0.012, Y(s) + 0.012, z1 - 0.03, z1 + 0.01, 'chassis'))
    return join(out)


def spare_and_rear():
    out = []
    # spare wheel lying flat under the frame
    sp, cap = WH.spare_wheel()
    M = np.array(Matrix.Translation((0, Y(10.55), 0.62)))
    out.append(sp.xf(M)); out.append(cap.xf(M))
    for s in (10.25, 10.85):
        out.append(box(-FX, FX, Y(s) - 0.03, Y(s) + 0.03, 0.44, 0.48, 'chassis'))
        for sx in (-1, 1):
            out.append(box(sx * 0.33, sx * 0.37, Y(s) - 0.02, Y(s) + 0.02, 0.46, FZ0 + 0.01, 'chassis'))
    out.append(cyl(0.05, 0.12, 10, 'x', (0.20, Y(10.55), 0.80), m='chassis'))
    # rear under-run protection beam with brackets
    out.append(prism(rrect(0.10, 0.12, 0.012, 2, cx=Y(11.90), cy=0.46), -1.13, 1.13, 'alu', plane='yz'))
    for sx in (-1, 1):
        out.append(box(sx * 1.13, sx * 1.165, Y(11.848), Y(11.948), 0.395, 0.525, 'black_plastic'))
        bx = sx * 0.50
        pl = [(Y(11.30), FZ0 + 0.05), (Y(11.66), FZ0 + 0.05), (Y(11.86), 0.52), (Y(11.86), 0.42), (Y(11.70), 0.42)]
        out.append(prism(pl, bx - 0.012, bx + 0.012, 'chassis', plane='yz'))
        out.append(box(bx - 0.08, bx + 0.08, Y(11.30), Y(11.66), FZ0 + 0.04, FZ0 + 0.052, 'chassis'))
        out.append(tube([(bx, Y(11.84), 0.47), (sx * 0.86, Y(11.84), 0.47)], 0.0, 4, 'chassis') if False else Geo())
    # frame end cross member with tow hook
    out.append(box(-FX, FX, Y(11.70), Y(11.74), 0.70, 1.02, 'chassis'))
    for sx in (-1, 1):
        out.append(cyl(0.05, 0.012, 12, 'y', (sx * 0.20, Y(11.74), 0.86), m='black_gloss'))
    out.append(cbox(0, Y(11.775), 0.80, 0.14, 0.07, 0.10, 'chassis'))
    out.append(tube(arc_pts((0, Y(11.80), 0.80), 0.05, -90, 90, 6, 'yz'), 0.014, 6, 'chassis'))
    return join(out)


def cab_underside():
    out = []
    # cab floor plate (underside) and engine tunnel sides, black
    out.append(box(-1.17, 1.17, Y(0.10), Y(1.98), 1.13, 1.15, 'black_satin'))
    out.append(box(-1.19, 1.19, Y(1.96), Y(2.0), 1.13, 1.28, 'black_satin'))
    # front mudguards behind the front wheels with rubber flap
    for sx in (-1, 1):
        g = prism([(Y(1.985), 1.262), (Y(2.075), 1.262), (Y(2.125), 0.62), (Y(2.105), 0.56), (Y(2.06), 0.56), (Y(2.03), 1.0)],
                  sx * 0.84 if sx > 0 else sx * 1.242, sx * 1.242 if sx > 0 else sx * 0.84, 'black_plastic', plane='yz')
        out.append(g)
        out.append(box(sx * 0.86, sx * 1.235, Y(2.085) - 0.005, Y(2.085) + 0.005, 0.24, 0.58, 'rubber_flap'))
    return join(out)


def arch_liner():
    """Inner front wheel arch (left): tunnel surface above the tyre, closes the cab underside."""
    yc = Y(WH.FRONT_S)
    out = []
    pts = []
    for ph in np.linspace(18, 90, 10):
        pts.append((yc - 0.635 * math.cos(math.radians(ph)), 0.5 + 0.635 * math.sin(math.radians(ph))))
    pts.append((Y(1.99), 1.135))
    path = [(1.24, p[0], p[1]) for p in pts]
    v = []
    f = []
    for (x, y, z) in path:
        v.append((1.238, y, z)); v.append((0.62, y, z))
    for i in range(len(path) - 1):
        f.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    out.append(Geo(v, f, ['black_satin'] * len(f)))
    # inner wall
    wall = [(p[0], p[1]) for p in pts] + [(Y(1.99), 1.16), (pts[0][0], 1.16)]
    out.append(prism(wall, 0.60, 0.62, 'black_satin', plane='yz'))
    return join(out)


def build():
    emit(frame(), 'frame', G2, td=0.5, sharp=30)
    emit(front_axle(), 'front_axle', G2, td=0.5)
    emit(powertrain(), 'powertrain', G2, td=0.4)
    emit(rear_axles(), 'rear_axles', G2, td=0.5)
    emit_lr(side_guard(), 'side_guard', G2, td=1.0, bevel=0.0)
    emit(tank_fuel(), 'fuel_tank', G2, td=1.0, sharp=50)
    emit(battery_box(), 'battery_box', G2, td=0.8)
    emit(exhaust_box(), 'exhaust_box', G2, td=0.9, sharp=50)
    emit(adblue_tank(), 'adblue', G2, td=0.8, sharp=50)
    # air tanks: two on the left behind the battery box, three on the right
    t1 = emit(air_tank(0.64, 5.70, 0.80, 0.60), 'air_tank', G2, td=0.7)
    dup(t1, T(0.0, 0.0, 0.27))
    dup(t1, T(-1.28, Y(4.62) - Y(5.70), 0.0))
    dup(t1, T(-1.28, Y(4.62) - Y(5.70), 0.27))
    dup(t1, T(-1.28, Y(5.60) - Y(5.70), 0.0))
    emit(tool_box(-1.16, -0.62, 5.62, 6.50, 0.46, 0.94), 'tool_box', G2, td=0.7, bevel=0.006)
    # air dryer (right)
    dry = cyl(0.075, 0.22, 12, 'z', (-0.60, Y(6.75), 0.70), m='alu_cast', bevel=0.012) + cbox(-0.56, Y(6.75), 0.94, 0.14, 0.14, 0.05, 'chassis')
    emit(dry, 'air_dryer', G2, td=0.6)
    f1 = emit(tandem_fender(WH.R1_S), 'tandem_fender', G2, td=0.8)
    dup(f1, T(0, WH.R2_S - WH.R1_S, 0))
    dup(f1, Matrix.Diagonal((-1, 1, 1, 1)))
    dup(f1, Matrix.Diagonal((-1, 1, 1, 1)) @ T(0, WH.R2_S - WH.R1_S, 0))
    # fender stays (stainless flat bars)
    st = []
    for (s_top, s_bot) in ((WH.R1_S - 0.50, WH.R1_S - 0.74), (WH.R2_S + 0.50, WH.R2_S + 0.74)):
        st.append(sweep([(-0.02, -0.004), (0.02, -0.004), (0.02, 0.004), (-0.02, 0.004)], [(1.20, Y(s_top), 0.99), (1.20, Y(s_bot), 1.06)], 'stainless', up=(1, 0, 0)))
    emit_lr(join(st), 'fender_stay', G2, td=0.6)
    flap = mud_flap(0.62, 1.238, WH.R2_S + 0.66, 0.20, 0.96)
    emit_lr(flap, 'mud_flap_rear', G2, td=0.7)
    flap2 = mud_flap(0.62, 1.238, WH.R1_S - 0.66, 0.62, 0.96)
    emit_lr(flap2, 'mud_flap_mid', G2, td=0.5)
    emit(spare_and_rear(), 'spare_rear', G2, td=0.8)
    emit(cab_underside(), 'cab_underside', G2, td=0.4)
    emit_lr(arch_liner(), 'arch_liner', G2, td=0.3, sharp=60)
