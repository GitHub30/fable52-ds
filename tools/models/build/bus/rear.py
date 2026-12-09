"""Rear end: bumper, combination lamps, hatch hardware, plate, rear wiper, rear destination sign, high markers, exhaust."""
import math, numpy as np
from lib import *
from shell import *
from parts import *
from body import rect, rear_rect, RW_X, RW_Z0, RW_Z1, EH_X, EH_Z0, EH_Z1

RBP = np.array([(0.262, -0.050), (0.268, -0.020), (0.276, 0.000), (0.292, 0.022), (0.32, 0.038), (0.50, 0.045), (0.545, 0.041),
                (0.570, 0.030), (0.582, 0.012), (0.588, -0.004), (0.592, -0.030)])


def rtaper(t):
    a = np.abs(np.asarray(t) - UTOT)          # distance from the rear centre in parameter units
    return 1.0 - 0.82 * np.clip((a - UF) / UC, 0.0, 1.0)


def rbumper_fn(t, z):
    t = np.asarray(t, dtype=np.float64); z = np.asarray(z, dtype=np.float64)
    t, z = np.broadcast_arrays(t, z)
    d = np.interp(z, RBP[:, 0], RBP[:, 1])
    d = np.where(d > 0, d * rtaper(t), d)
    u = t2u(t)
    return wall(u, z) + plan_out(u, z) * d[..., None]


def rear_bumper():
    t0, t1 = US1, 2 * UTOT - US1
    tt = np.concatenate([np.linspace(t0, US1 + UC, 10), np.linspace(US1 + UC, UTOT + UF, 31)[1:-1], np.linspace(UTOT + UF, t1, 10)])
    g = grid(rbumper_fn, tt, RBP[:, 0], m='skirt', normals=False)
    caps = []
    for t_end, rev in ((t0, True), (t1, False)):
        pts = rbumper_fn(np.full(len(RBP), t_end), RBP[:, 0])
        f = [tuple(range(len(pts)))[::-1]] if rev else [tuple(range(len(pts)))]
        caps.append(Geo(pts, f, ['skirt']))
    det = [g] + caps
    # reflectors on the bumper corners, rubber step strips
    for xl in (-0.96, 0.96):
        M = surf_frame(rbumper_fn, rear_t(xl, 0.42), 0.42, 0.0)
        det.append(rbox(-0.045, 0.045, -0.022, 0.022, -0.004, 0.004, 0.01, 'red_plastic').xf(M))
        det.append(rbox(-0.05, 0.05, -0.027, 0.027, -0.006, 0.002, 0.01, 'black_plastic').xf(M))
    for xl in (-0.55, 0.55):
        M = surf_frame(rbumper_fn, rear_t(xl, 0.50), 0.50, 0.0)
        det.append(rbox(-0.13, 0.13, -0.008, 0.008, -0.003, 0.003, 0.004, 'stainless').xf(M))
    return det


def combination_lamps():
    det = []; gl = []
    cells = [('M_lens_red', 1.125, 1.300), ('M_lens_amber', 0.955, 1.115), ('M_lens_clear', 0.795, 0.945), ('M_lens_red', 0.625, 0.785)]
    for side in (1, -1):
        xc = side * 0.905
        zc = 0.9625
        M = surf_frame(wall_t, rear_t(xc, zc), zc, 0.0)
        # housing proud of the panel
        det.append(rbox(-0.105, 0.105, -0.358, 0.358, -0.004, 0.034, 0.02, 'black_plastic', 3).xf(M))
        for m, z0, z1 in cells:
            Mc = M @ np.array(Matrix.Translation((0, (z0 + z1) / 2 - zc, 0.036)))
            d, g = lamp_cell(0.185, z1 - z0, 0.03, m, 'reflector', 0.012, 'flat')
            det.append(d.xf(Mc))
            gl.append(g.xf(Mc))
            det.append(ring_plate(0.199, z1 - z0 + 0.014, 0.018, 0.009, -0.002, 0.002, 'black_satin').xf(Mc))
            # inner bulb / LED detail
            for k in range(3):
                det.append(lathe([(0.0, -0.028), (0.016, -0.028), (0.013, -0.016), (0.0, -0.014)], 10, 'z',
                                 origin=((k - 1) * 0.055, 0.0, 0.0), m='lamp_white').xf(Mc))
    # high-level red markers on the rear roof corners and a high stop lamp
    for side in (1, -1):
        u = side * (UTOT - UF - 0.10)
        M = surf_frame(roof_strip, u, 0.30, 0.004)
        det.append(rbox(-0.045, 0.045, -0.02, 0.02, -0.006, 0.012, 0.012, 'black_plastic').xf(M))
        gl.append(rbox(-0.040, 0.040, -0.016, 0.016, 0.012, 0.024, 0.01, 'M_lens_red').xf(M))
    M = surf_frame(wall_t, UTOT, 2.56, 0.0)
    det.append(rbox(-0.20, 0.20, -0.028, 0.028, -0.004, 0.018, 0.012, 'black_plastic').xf(M))
    gl.append(rbox(-0.185, 0.185, -0.018, 0.018, 0.018, 0.026, 0.008, 'M_lens_red').xf(M))
    # rear view camera
    Mc = surf_frame(wall_t, UTOT, 2.64, 0.0)
    det.append(rbox(-0.045, 0.045, -0.035, 0.035, -0.004, 0.06, 0.012, 'dark_grey').xf(Mc))
    det.append(cyl(0.014, 0.008, 12, 'z', (0, -0.005, 0.06), m='black_gloss').xf(Mc))
    return det, gl


PLATES = []


def hatch_hardware():
    det = []
    # hinges at the top of the engine hatch
    for xl in (-0.52, 0.52):
        M = surf_frame(wall_t, rear_t(xl, EH_Z1 - 0.02), EH_Z1 - 0.02, 0.0)
        det.append(rbox(-0.035, 0.035, -0.05, 0.05, -0.003, 0.012, 0.006, 'steel').xf(M))
        det.append(cyl(0.008, 0.08, 10, 'x', (-0.04, 0.035, 0.013), m='steel').xf(M))
    # handle and lock
    M = surf_frame(wall_t, UTOT, 0.66, 0.0)
    det.append(rbox(-0.08, 0.08, -0.018, 0.018, -0.003, 0.008, 0.008, 'black_satin').xf(M))
    det.append(rbox(-0.06, 0.06, -0.008, 0.004, 0.008, 0.020, 0.004, 'chrome_dark').xf(M))
    # number plate (right of centre) with licence lamp above
    xl = -0.40
    M = surf_frame(wall_t, rear_t(xl, 0.75), 0.75, 0.006)
    PLATES.append(number_plate(M))
    det.append(rbox(-0.23, 0.23, -0.12, 0.12, -0.006, 0.0, 0.015, 'black_satin').xf(M))
    Ml = surf_frame(wall_t, rear_t(xl, 0.905), 0.905, 0.0)
    det.append(rbox(-0.06, 0.06, -0.022, 0.022, -0.003, 0.03, 0.01, 'chrome_dark').xf(Ml))
    det.append(rbox(-0.045, 0.045, -0.024, -0.012, 0.004, 0.026, 0.006, 'lamp_white').xf(Ml))
    return det


def rear_wiper_and_sign():
    det = []
    fn_g = offset_fn(wall_t, -0.0045)
    p0 = (rear_t(0.62, 1.79), 1.79); p1 = (rear_t(-0.10, 2.08), 2.08)
    t = np.linspace(0, 1, 10)
    tt = p0[0] + (p1[0] - p0[0]) * t; zz = p0[1] + (p1[1] - p0[1]) * t
    pp = on_surf(fn_g, tt, zz, 0.0); nn = surf_normals(fn_g, tt, zz)
    lift = 0.028 - 0.01 * t
    det.append(sweep([(-0.008, -0.005), (0.008, -0.005), (0.008, 0.005), (-0.008, 0.005)], [tuple(p) for p in pp + nn * lift[:, None]], 'black_satin', up=tuple(nn[0])))
    tb = np.linspace(0.15, 1.0, 10)
    tt = p0[0] + (p1[0] - p0[0]) * tb; zz = p0[1] + (p1[1] - p0[1]) * tb
    bp = on_surf(fn_g, tt, zz, 0.0)
    det.append(sweep([(-0.006, 0.003), (0.006, 0.003), (0.004, 0.014), (-0.004, 0.014)], [tuple(p) for p in bp], 'black_satin', up=tuple(nn[0])))
    M = surf_frame(wall_t, p0[0], 1.74, 0.0)
    det.append(lathe([(0.0, 0.035), (0.016, 0.035), (0.024, 0.024), (0.026, 0.0)], 12, 'z', m='black_satin').xf(M))
    # rear destination sign hung inside behind the rear glass
    M = surf_frame(wall_t, UTOT, 2.265, -0.06)
    det.append(rbox(-0.43, 0.43, -0.125, 0.125, -0.10, 0.0, 0.015, 'black_satin').xf(M))
    m = image_mat('led_rear', led_sign_image('教習車', 96, 22, 'led_rear'), 0.0, 0.3)
    led = decal_rect(0.78, 0.18, 0.0015, m)
    return det, led.xf(M)


def exhaust():
    det = []
    x, s = -0.62, 10.20
    path = [(x, Y(s - 0.6), 0.34), (x, Y(s - 0.1), 0.33), (x - 0.02, Y(s + 0.05), 0.30)]
    det.append(tube(fillet_path(path, 0.08, 4), 0.045, 14, 'steel_dark', cap=False))
    det.append(lathe([(0.046, 0.0), (0.050, 0.0), (0.050, 0.10), (0.046, 0.10)], 14, 'y', origin=(x - 0.02, Y(s + 0.05) - 0.10, 0.30), m='heatshield'))
    return det


def build():
    emit(join(rear_bumper()), 'rear_bumper', 'Details', td=0.9, sharp=50, recalc=True)
    d, g = combination_lamps()
    emit(join(d), 'rear_lamps', 'Details', td=2.0, sharp=40, recalc=True)
    emit(join(g), 'rear_lamp_lenses', 'Glass', sharp=40, recalc=True)
    emit(join(hatch_hardware()), 'rear_hardware', 'Details', td=1.5, sharp=40, recalc=True)
    emit(join(PLATES), 'rear_plate', 'Details', td=3.0, sharp=40, recalc=True)
    d, led = rear_wiper_and_sign()
    emit(join(d), 'rear_wiper_sign', 'Details', td=1.0, sharp=40, recalc=True)
    emit(led, 'dest_rear_led', 'Details', td=3.0, recalc=False)
    emit(join(exhaust()), 'exhaust', 'Details', td=0.8, sharp=40, recalc=True)
