"""Front end: bumper, lamp units, plate, destination box, wipers, mirrors, under-mirror, marker lamps."""
import math, numpy as np
from lib import *
from shell import *
import shell as S
from parts import *
from body import rect, front_holes, HL_U0, HL_U1, HL_Z0, HL_Z1, DB_U, DB_Z0, DB_Z1, WS_U, WS_Z0

# bumper profile (z, outward offset from the wall)
BP = np.array([(0.262, -0.050), (0.268, -0.020), (0.276, 0.000), (0.292, 0.013), (0.33, 0.020), (0.45, 0.024), (0.51, 0.023),
               (0.535, 0.019), (0.552, 0.010), (0.561, -0.004), (0.566, -0.030)])
BU1 = US0 + 0.022     # bumper wraps to s = 0.362


def taper(u):
    return 1.0 - 0.845 * np.clip((np.abs(u) - UF) / UC, 0.0, 1.0)


def bumper_fn(u, z):
    u = np.asarray(u, dtype=np.float64); z = np.asarray(z, dtype=np.float64)
    u, z = np.broadcast_arrays(u, z)
    d = np.interp(z, BP[:, 0], BP[:, 1])
    d = np.where(d > 0, d * 2.0 * taper(u), d)
    p = wall(u, z)
    n = plan_out(u, z)
    return p + n * d[..., None]


def bumper():
    uu = np.concatenate([np.linspace(-BU1, -UF, 10), np.linspace(-UF, UF, 31)[1:-1], np.linspace(UF, BU1, 10)])
    g = grid(bumper_fn, uu, BP[:, 0], m='black_plastic', normals=False)
    # end caps
    caps = []
    for u_end, rev in ((BU1, False), (-BU1, True)):
        pts = bumper_fn(np.full(len(BP), u_end), BP[:, 0])
        f = [tuple(range(len(pts)))] if not rev else [tuple(range(len(pts)))[::-1]]
        caps.append(Geo(pts, f, ['black_plastic']))
    # lower grey valance strip (step) under the plate area
    return join([g] + caps)


PLATES = []


def bumper_bits():
    det = []; gl = []
    # number plate
    M = surf_frame(bumper_fn, 0.0, 0.420, 0.0)
    PLATES.append(number_plate(M))
    # tow hook covers and centre slots
    for u in (-0.43, 0.43):
        M = surf_frame(bumper_fn, u, 0.410, 0.0)
        det.append(rbox(-0.075, 0.075, -0.035, 0.035, -0.004, 0.004, 0.01, 'black_satin').xf(M))
        det.append(rbox(-0.06, 0.06, -0.022, 0.022, 0.004, 0.006, 0.006, 'dark_grey').xf(M))
    # small fog / position lamps in the bumper corners (clear lenses, front)
    for u in (-0.86, 0.86):
        M = surf_frame(bumper_fn, u, 0.410, -0.002)
        d, g = lamp_cell(0.13, 0.055, 0.025, 'M_lens_clear', 'reflector', 0.01, 'flat')
        det.append(ring_plate(0.15, 0.072, 0.014, 0.012, -0.002, 0.006, 'chrome_dark').xf(M))
        det.append(d.xf(M)); gl.append(g.xf(M))
        # side reflector (opaque) on the bumper corner
    for side in (1, -1):
        M = surf_frame(bumper_fn, side * (US0 - 0.11), 0.40, 0.0)
        det.append(rbox(-0.035, 0.035, -0.018, 0.018, -0.003, 0.004, 0.008, 'amber_plastic').xf(M))
    # rubber corner protectors (darker band) along the bumper bottom lip
    return det, gl


def lamp_units():
    det = []; gl = []
    fn_bez = offset_fn(wall, -0.010)
    cells = {
        'upper': (0.705, 0.895, 0.748, 0.872),
        'lower': (0.705, 0.895, 0.598, 0.712),
        'turn': (UF + 0.005, UF + 0.150, 0.600, 0.872),
    }
    for side in (1, -1):
        holes = []
        polys = {}
        for k, (u0, u1, z0, z1) in cells.items():
            p = rect(u0, u1, z0, z1, 0.014, 2, 0.03)
            if side < 0:
                p = p[::-1].copy(); p[:, 0] *= -1
            polys[k] = p
            holes.append(p)
        hole = rect(HL_U0, HL_U1, HL_Z0, HL_Z1, 0.04, 3, 0.04)
        if side < 0:
            hole = hole[::-1].copy(); hole[:, 0] *= -1
        det.append(panel(fn_bez, offset_poly(hole, 0.012), holes, None, None, m='black_plastic', flange=0.0))
        for k, p in polys.items():
            depth = 0.060 if k != 'turn' else 0.045
            det.append(recess(fn_bez, p, 0.0, -depth, 'chrome_dark', 'reflector'))
            u0, u1, z0, z1 = cells[k]
            uc = side * 0.5 * (u0 + u1); zc = 0.5 * (z0 + z1)
            if k == 'turn':
                gl.append(slab(wall, offset_poly(p, -0.002), -0.014, -0.006, 'M_lens_amber', maxseg=0.02))
                continue
            # cover glass, flush
            gl.append(slab(wall, offset_poly(p, -0.002), -0.0125, -0.0085, 'M_glass_clear', maxseg=0.03))
            M = surf_frame(fn_bez, uc, zc, -depth)
            if k == 'upper':
                # projector + LED DRL strip along the top
                det.append(lathe([(0.0, 0.0), (0.050, 0.0), (0.050, 0.010), (0.040, 0.034), (0.034, 0.036)], 20, 'z', m='chrome').xf(M))
                det.append(lathe([(0.034, 0.036), (0.034, 0.030), (0.0, 0.030)], 20, 'z', m='black_satin').xf(M))
                gl.append(lathe([(0.033, 0.036), (0.028, 0.046), (0.016, 0.0515), (0.0, 0.053)], 20, 'z', m='M_lens_clear').xf(M))
                Mx = surf_frame(fn_bez, uc + side * 0.0, z1 - 0.014, -0.022)
                gl.append(rbox(-0.080, 0.080, -0.0045, 0.0045, -0.004, 0.004, 0.003, 'M_lens_clear').xf(Mx))
                det.append(rbox(-0.083, 0.083, -0.0065, 0.0065, -0.008, -0.003, 0.003, 'chrome_dark').xf(Mx))
            else:
                # parabolic reflector with bulb shield
                det.append(lathe([(0.0, 0.002), (0.030, 0.004), (0.048, 0.016), (0.056, 0.034)], 20, 'z', m='reflector').xf(M))
                gl.append(lathe([(0.0, 0.034), (0.012, 0.032), (0.016, 0.024), (0.010, 0.016), (0.0, 0.014)], 12, 'z', m='M_lens_clear').xf(M))
                det.append(lathe([(0.0, 0.040), (0.013, 0.039), (0.014, 0.036)], 12, 'z', m='chrome').xf(M))
    return det, gl


def dest_box_front():
    det = []; gl = []
    hole = rect(-DB_U, DB_U, DB_Z0, DB_Z1, 0.05, 4, 0.04)
    det.append(recess(wall, hole, -0.006, -0.085, 'black_satin', 'black_satin', grid=(np.linspace(-0.9, 0.9, 13), np.linspace(2.41, 2.66, 3))))
    m = image_mat('led_front', led_sign_image('教習車', 120, 22, 'led_front'), 0.0, 0.3)
    fn = offset_fn(wall, -0.080)
    uu = np.linspace(-0.74, 0.74, 17); zz = np.array([2.438, 2.632])
    g = grid(fn, uu, zz, m=m, normals=True)
    U, Z = np.meshgrid(uu, zz, indexing='ij')
    g.duv = np.column_stack([(U.ravel() + 0.74) / 1.48, (Z.ravel() - 2.438) / 0.194])
    g.m = [m] * len(g.f)
    det.append(g)
    gl.append(panel(offset_fn(wall, -0.005), offset_poly(hole, -0.004), [], np.linspace(-0.9, 0.9, 13), np.linspace(2.41, 2.66, 3), m='M_glass_clear', flange=0.0))
    return det, gl


def wipers():
    out = []
    fn_g = offset_fn(wall, -0.0045)
    for (u0, z0), (u1, z1) in (((-0.60, 1.045), (-0.05, 1.66)), ((0.58, 1.045), (0.06, 1.66))):
        n = 12
        t = np.linspace(0, 1, n)
        uu = u0 + (u1 - u0) * t; zz = z0 + (z1 - z0) * t
        # arm: lifted off the glass, highest at the knuckle
        lift = 0.030 + 0.018 * np.sin(np.clip(t / 0.25, 0, 1) * PI / 2) - 0.012 * t
        arm = on_surf(fn_g, uu, zz, 0.0)
        nn = surf_normals(fn_g, uu, zz)
        apath = arm + nn * lift[:, None]
        out.append(sweep([(-0.009, -0.006), (0.009, -0.006), (0.009, 0.006), (-0.009, 0.006)], [tuple(p) for p in apath[:-1]], 'black_satin',
                         up=tuple(nn[0])))
        # blade: from 18 % to the tip, close to the glass
        tb = np.linspace(0.16, 1.02, 14)
        ub = u0 + (u1 - u0) * tb; zb = z0 + (z1 - z0) * tb
        bp = on_surf(fn_g, ub, zb, 0.0)
        nb = surf_normals(fn_g, ub, zb)
        out.append(sweep([(-0.007, 0.003), (0.007, 0.003), (0.005, 0.016), (-0.005, 0.016)], [tuple(p) for p in bp], 'black_satin', up=tuple(nb[5])))
        out.append(sweep([(-0.0015, 0.0005), (0.0015, 0.0005), (0.0015, 0.003), (-0.0015, 0.003)], [tuple(p) for p in bp], 'rubber', up=tuple(nb[5])))
        # pivot
        M = surf_frame(wall, u0, z0 - 0.0, 0.0)
        out.append(lathe([(0.0, 0.040), (0.018, 0.040), (0.026, 0.030), (0.030, 0.0)], 12, 'z', m='black_satin').xf(M))
    return join(out)


def mirror_arm(pts, r=0.016):
    return tube(fillet_path(pts, 0.07, 5), r, 10, 'black_satin')


def mirrors():
    det = []; faces = []
    # right (driver side): short arm from the upper front corner, big head beside the windscreen top
    base_r = np.array([-1.08, Y(0.205), 2.585])
    head_r = np.array([-1.445, Y(0.02), 2.03])
    det.append(mirror_arm([tuple(base_r), (-1.30, Y(0.12), 2.62), (-1.445, Y(0.04), 2.55), tuple(head_r + [0, 0.0, 0.20])]))
    det.append(cbox(base_r[0] + 0.02, base_r[1], base_r[2], 0.07, 0.09, 0.08, 'black_satin'))
    # left: long forward arm, head well ahead of the windscreen
    base_l = np.array([1.08, Y(0.205), 2.585])
    head_l = np.array([1.40, Y(-0.46), 2.06])
    det.append(mirror_arm([tuple(base_l), (1.22, Y(0.05), 2.66), (1.36, Y(-0.30), 2.62), (1.40, Y(-0.46), 2.50), tuple(head_l + [0, 0, 0.21])]))
    det.append(cbox(base_l[0] - 0.02, base_l[1], base_l[2], 0.07, 0.09, 0.08, 'black_satin'))
    for nm, hc, w, h in (('R', head_r, 0.23, 0.37), ('L', head_l, 0.24, 0.39)):
        n = mirror_normal(hc)
        M = orient_towards(hc, n)
        hous, face = mirror_head(w, h, 0.062, 0.035)
        det.append(hous.xf(M))
        faces.append((nm, face.xf(M)))
        # clamp on the arm
        det.append(cyl(0.024, 0.05, 10, 'z', (0, 0, 0), m='black_satin').xf(M @ np.array(Matrix.Translation((0, h / 2 - 0.02, -0.05)))))
    # convex wide-angle heads (chrome glass, Details)
    for hc, arm_from in ((np.array([-1.30, Y(-0.02), 2.40]), np.array([-1.30, Y(0.10), 2.61])),
                         (np.array([1.30, Y(-0.33), 2.40]), np.array([1.30, Y(-0.20), 2.64]))):
        n = mirror_normal(hc) * np.array([1.0, 1.0, 1.0]) + np.array([0, 0, -0.3])
        n /= np.linalg.norm(n)
        M = orient_towards(hc, n)
        det.append(lathe([(0.0, -0.05), (0.060, -0.045), (0.088, -0.020), (0.092, 0.0), (0.084, 0.006)], 16, 'z', m='black_plastic').xf(M))
        det.append(lathe([(0.0, 0.016), (0.045, 0.012), (0.080, 0.004)], 16, 'z', m='chrome').xf(M))
        det.append(mirror_arm([tuple(arm_from), tuple(hc + M[:3, 2] * -0.05 + [0, 0, 0.02])], 0.011))
    # front under-mirror on the upper left corner, looking down at the area ahead of the bumper
    um = np.array([0.88, Y(-0.20), 2.56])
    det.append(mirror_arm([(0.98, Y(0.17), 2.72), (0.93, Y(-0.05), 2.74), tuple(um + [0, 0, 0.10])], 0.012))
    nd = (EYE - um) / np.linalg.norm(EYE - um) + np.array([0.0, -0.55, -0.9]); nd /= np.linalg.norm(nd)
    M = orient_towards(um, nd)
    det.append(lathe([(0.0, -0.05), (0.080, -0.045), (0.112, -0.018), (0.116, 0.0), (0.108, 0.006)], 18, 'z', m='black_plastic').xf(M))
    det.append(lathe([(0.0, 0.018), (0.06, 0.013), (0.104, 0.004)], 18, 'z', m='chrome').xf(M))
    return det, faces


def marker_lamps():
    det = []
    for side in (1, -1):
        u = side * (UF + 0.12)
        M = surf_frame(roof_strip, u, 0.35, 0.0)
        det.append(rbox(-0.05, 0.05, -0.018, 0.018, -0.004, 0.014, 0.012, 'white_plastic').xf(M))
        det.append(rbox(-0.055, 0.055, -0.022, 0.022, -0.006, 0.004, 0.012, 'black_plastic').xf(M))
    # front lid key lock and handle recess
    M = surf_frame(wall, 0.0, 0.66, 0.0)
    det.append(rbox(-0.06, 0.06, -0.014, 0.014, -0.004, 0.002, 0.008, 'black_satin').xf(M))
    det.append(cyl(0.011, 0.004, 12, 'z', (0.10, 0.0, 0.0), m='chrome').xf(M))
    # visor rails / small bars below the destination box
    for u in (-0.42, 0.42):
        M = surf_frame(wall, u, 2.372, 0.0)
        det.append(rbox(-0.10, 0.10, -0.008, 0.008, -0.004, 0.010, 0.006, 'black_satin').xf(M))
    return det


def build():
    emit(bumper(), 'front_bumper', 'Details', td=0.9, sharp=50, recalc=True)
    d, g = bumper_bits()
    emit(join(d), 'front_bumper_bits', 'Details', td=1.4, sharp=40, recalc=True)
    emit(join(g), 'front_bumper_lenses', 'Glass', recalc=True, sharp=40)
    emit(join(PLATES), 'front_plate', 'Details', td=3.0, sharp=40, recalc=True)
    d, g = lamp_units()
    emit(join(d), 'front_lamps', 'Details', td=2.0, sharp=40, recalc=True)
    emit(join(g), 'front_lamp_lenses', 'Glass', recalc=True, sharp=40)
    d, g = dest_box_front()
    emit(join(d[:1]), 'dest_front_box', 'Details', td=0.8, recalc=False)
    emit(d[1], 'dest_front_led', 'Details', td=3.0, recalc=False)
    emit(join(g), 'dest_front_glass', 'Glass', recalc=False)
    emit(wipers(), 'wipers', 'Details', td=1.2, sharp=40, recalc=True)
    det, faces = mirrors()
    emit(join(det), 'mirrors', 'Details', td=1.2, sharp=40, recalc=True)
    for nm, f in faces:
        emit(f, 'mirrorface_main_' + nm, 'Details', td=0.3, recalc=False, sharp=None)
    emit(join(marker_lamps()), 'front_markers', 'Details', td=1.2, sharp=40, recalc=True)
