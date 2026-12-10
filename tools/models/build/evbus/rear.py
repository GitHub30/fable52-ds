"""Rear end: bumper, lamp stacks (amber / red / red + clear reverse) in the silver corner frames, high-mount stop lamp,
clearance lamps, reflectors, plate with lamp, hatch handles, rear camera."""
import math, numpy as np
from lib import *
from shell import *
from parts import *
import body as B
import front as FR


def rear_frame(x, z, d=0.0):
    t = float(rear_t(x, z))
    return np.array(surf_frame(wall_t, t, z, d)), t


def round_lamp(M, r, lens_m, inner='reflector'):
    det = [lathe([(r + 0.014, -0.004), (r + 0.014, 0.006), (r + 0.006, 0.012), (r + 0.001, 0.007), (r + 0.001, -0.040), (0.0, -0.040)], 28, 'z', m='chrome_dark').xf(M),
           lathe([(0.0, -0.034), (r * 0.5, -0.032), (r, -0.020)], 28, 'z', m=inner).xf(M)]
    # LED ring inside
    det.append(lathe([(r * 0.62, -0.019), (r * 0.80, -0.019), (r * 0.80, -0.014), (r * 0.62, -0.014)], 28, 'z', m='lamp_white').xf(M))
    gl = [lathe([(0.0, 0.010), (r * 0.6, 0.008), (r + 0.001, 0.003)], 28, 'z', m=lens_m).xf(M)]
    return det, gl


def lamps():
    det = []; gl = []
    for sx in (1, -1):
        for z, lm in zip(B.RL_Z, ('M_lens_amber', 'M_lens_red', 'M_lens_red')):
            M, _ = rear_frame(sx * B.RL_X, z)
            d, g = round_lamp(M, B.RL_R, lm, 'red_plastic' if lm == 'M_lens_red' else ('amber_plastic' if lm == 'M_lens_amber' else 'reflector'))
            det += d; gl += g
        M, _ = rear_frame(sx * B.RL_X, B.RV_Z)
        d, g = round_lamp(M, 0.036, 'M_lens_clear', 'reflector')
        det += d; gl += g
        # red reflector low on the corner (part of the red lamp group, not lit)
        M, _ = rear_frame(sx * 0.98, 0.52)
        det.append(rbox(-0.022, 0.022, -0.045, 0.045, 0.0, 0.010, 0.008, 'red_plastic', 2).xf(M))
        # upper clearance lamps at the top corners of the black rear face
        M, _ = rear_frame(sx * 0.80, 2.60)
        det.append(rbox(-0.060, 0.060, -0.018, 0.018, -0.004, 0.006, 0.010, 'chrome_dark', 2).xf(M))
        gl.append(rbox(-0.054, 0.054, -0.013, 0.013, 0.004, 0.012, 0.009, 'M_lens_red', 2).xf(M))
    # high-mount stop lamp: thin red bar on the rear roof cap
    M = np.array(surf_frame(roof_strip, UTOT, 0.35, 0.0))
    M = np.array(surf_frame(lambda u, ph: roof_strip(t2u(u), ph), UTOT, 0.30, 0.0))
    det.append(rbox(-0.30, 0.30, -0.018, 0.018, -0.004, 0.006, 0.012, 'black_satin', 2).xf(M))
    gl.append(rbox(-0.285, 0.285, -0.011, 0.011, 0.004, 0.011, 0.008, 'M_lens_red', 2).xf(M))
    return det, gl


def plate_and_hatch():
    det = []; dec = []
    M, _ = rear_frame(0.42, 0.66, 0.004)
    det.append(number_plate(M))
    # plate lamp hood above the plate
    Ml, _ = rear_frame(0.42, 0.775, 0.0)
    det.append(rbox(-0.06, 0.06, -0.012, 0.012, 0.0, 0.03, 0.008, 'black_satin', 2).xf(Ml))
    # hatch handles / key locks (two small dark plates)
    for x in (-0.38, 0.0):
        Mh, _ = rear_frame(x, 1.22, 0.0)
        det.append(rbox(-0.065, 0.065, -0.05, 0.05, -0.002, 0.006, 0.01, 'black_satin', 2).xf(Mh))
        det.append(lathe([(0.0, 0.012), (0.012, 0.010), (0.014, 0.006)], 12, 'z', m='chrome').xf(Mh))
    # small vent grille left of centre
    Mg, _ = rear_frame(-0.52, 1.05, 0.0)
    det.append(rbox(-0.06, 0.06, -0.06, 0.06, -0.003, 0.004, 0.01, 'black_plastic', 2).xf(Mg))
    for k in range(6):
        det.append(box(-0.05, 0.05, -0.048 + k * 0.019, -0.040 + k * 0.019, 0.004, 0.007, 'dark_grey').xf(Mg))
    # rear camera above the window
    Mc, _ = rear_frame(0.0, 2.555, 0.0)
    det.append(rbox(-0.045, 0.045, -0.025, 0.025, -0.002, 0.035, 0.012, 'black_satin', 2).xf(Mc))
    det.append(lathe([(0.0, 0.040), (0.010, 0.038), (0.012, 0.034)], 12, 'z', m='black_gloss').xf(Mc))
    # rear wiper (parked at the bottom of the window)
    p0 = on_surf(wall_t, np.array([UTOT + 0.42]), np.array([B.RW_Z0 - 0.03]), 0.02)[0]
    det.append(cyl(0.018, 0.02, 10, 'y', tuple(p0 - np.array([0, 0.0, 0])), m='black_satin'))
    pts = [on_surf(wall_t, np.array([UTOT + 0.42 - 0.55 * k / 6]), np.array([B.RW_Z0 + 0.02]), 0.02)[0] for k in range(7)]
    det.append(tube(pts, 0.007, 6, 'black_satin'))
    return det, dec


def build():
    emit(FR.bumper_geo(False), 'rear_bumper', 'Details', td=0.8, sharp=40, recalc=True)
    d, g = lamps()
    emit(join(d), 'rear_lamps', 'Details', td=2.0, sharp=40, recalc=True)
    emit(join(g), 'rear_lens', 'Glass', recalc=True)
    d, dec = plate_and_hatch()
    emit(join(d), 'rear_bits', 'Details', td=1.5, sharp=40, recalc=True)
