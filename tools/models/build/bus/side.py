"""Side equipment: turn lamps (amber lenses), marker lamps, side destination sign, gutters, reflectors."""
import math, numpy as np
from lib import *
from shell import *
from parts import *

SIDE_TURN_S = (2.98, 6.62)
MARKER_S = (1.56, 4.10, 6.85, 9.30)


def side_items():
    det = []; gl = []
    for side in (1, -1):
        # side turn lamps (amber lenses), in a slim black housing on the panel
        for s in SIDE_TURN_S:
            if side > 0 and MD_S0 - 0.1 < s < MD_S1 + 0.1:
                continue
            u = float(us(s, side))
            M = surf_frame(wall, u, 0.80, 0.0)
            det.append(rbox(-0.075, 0.075, -0.032, 0.032, -0.004, 0.004, 0.012, 'black_plastic').xf(M))
            gl.append(rbox(-0.066, 0.066, -0.024, 0.024, 0.0035, 0.0075, 0.01, 'M_lens_amber').xf(M))
        # marker lamps on the skirt (opaque amber, steady lamps)
        for s in MARKER_S:
            u = float(us(s, side))
            M = surf_frame(wall, u, 0.40, 0.0)
            det.append(rbox(-0.040, 0.040, -0.019, 0.019, 0.004, 0.0092, 0.008, 'amber_plastic').xf(M))
        # rain gutter above the window band
        zs = Z_WIN1 + 0.030
        ss = np.linspace(0.40, 10.10, 60)
        pts = wall(us(ss, side), np.full(len(ss), zs))
        n = plan_out(us(ss, side), np.full(len(ss), zs))
        path = pts + n * 0.0
        prof = [(-0.002, -0.004), (0.010, -0.004), (0.012, 0.006), (0.004, 0.010), (-0.002, 0.010)]
        g = sweep(prof, [tuple(p) for p in path], 'black_satin', up=(0, 0, 1))
        if side < 0:
            g = sweep([(-a, b) for a, b in prof][::-1], [tuple(p) for p in path], 'black_satin', up=(0, 0, 1))
        det.append(g)
    # side destination sign behind the first left pane (upper part)
    s0, s1 = 1.58, 2.54
    M = surf_frame(wall, float(us(0.5 * (s0 + s1), 1)), 2.225, -0.060)
    det.append(rbox(-0.50, 0.50, -0.165, 0.165, -0.12, 0.0, 0.012, 'black_satin').xf(M))
    m = image_mat('led_side', led_sign_image('教習車', 72, 22, 'led_side'), 0.0, 0.3)
    led = decal_rect(0.86, 0.26, 0.0015, m).xf(M)
    return det, gl, led


def build():
    d, g, led = side_items()
    emit(join(d), 'side_items', 'Details', td=1.2, sharp=40, recalc=True)
    emit(join(g), 'side_lenses', 'Glass', sharp=40, recalc=True)
    emit(led, 'dest_side_led', 'Details', td=3.0, recalc=False)
