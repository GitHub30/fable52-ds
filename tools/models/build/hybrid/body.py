"""Cut lines and faces of the outer skin (left half), in chart space."""
import numpy as np, math
import shapely, shapely.geometry as sg, shapely.ops as so
import surf, core
from core import catmull, arc, rrect

XF, XR_, RW = surf.X_FA, surf.X_RA, surf.R_WHEEL
R_OPEN, R_MOULD = 0.375, 0.425


def fx(x):
    """side reference image x -> car x (the image has its front wheel 37 mm too far forward)."""
    if x <= 0.9: return x
    if x <= 1.357: return x - 0.037 * (x - 0.9) / 0.457
    return 1.32 + (x - 1.357) * (0.98 / 0.943)


class Cuts:
    def __init__(self, sk):
        self.sk = sk
        self.lines = {}
        self.m = 0.06     # seam margin

    def _ext(self, c, e0, e1):
        c = np.asarray(c)
        if e0:
            d = c[0] - c[min(3, len(c) - 1)]; d /= (np.linalg.norm(d) + 1e-12); c = np.vstack([c[0] + d * e0, c])
        if e1:
            d = c[-1] - c[-min(4, len(c))]; d /= (np.linalg.norm(d) + 1e-12); c = np.vstack([c, c[-1] + d * e1])
        return c

    def seg(self, spec, smooth=True, step=0.01):
        """spec: [(view, a, b), ...] -> chart polyline.  Consecutive keys of one view are splined in that view."""
        sk = self.sk
        views = {s[0] for s in spec}
        if len(views) == 1 and smooth:
            v = spec[0][0]
            k = np.array([(s[1], s[2]) for s in spec], float)
            d = catmull(k, False, step) if len(k) > 2 else np.linspace(k[0], k[1], max(2, int(np.linalg.norm(k[1] - k[0]) / step) + 1))
            us = sk.lift(v, d); us = us[~np.isnan(us[:, 0])]
            return sk.chart(us)
        pts = []
        for s in spec:
            us = sk.lift(s[0], [(s[1], s[2])])
            if np.isnan(us[0, 0]): raise ValueError(f'lift miss {s}')
            pts.append(sk.chart(us)[0])
        pts = np.array(pts)
        if not smooth or len(pts) < 3:
            return np.vstack([np.linspace(pts[i], pts[i + 1], max(2, int(np.linalg.norm(pts[i + 1] - pts[i]) / step) + 1)) for i in range(len(pts) - 1)])
        return catmull(pts, False, step)

    def add(self, name, *segs, ext=(0, 0), closed=False, smooth=True):
        parts = [self.seg(s[1:], False) if (len(s) and s[0] == 'lin') else self.seg(s, smooth) for s in segs]
        c = np.vstack(parts)
        if closed: c = np.vstack([c, c[:1]])
        c = self._ext(c, *ext)
        self.lines[name] = c
        return c


def S(*p): return [('S', a, b) for a, b in p]
def T(*p): return [('T', a, b) for a, b in p]
def F(*p): return [('F', a, b) for a, b in p]
def R(*p): return [('R', a, b) for a, b in p]


def build_cuts(sk):
    C = Cuts(sk); M = 0.09
    # ---------------- wheel arches (side)
    for nm, cx in (('f', XF), ('r', XR_)):
        for tag, r in (('open', R_OPEN), ('mould', R_MOULD)):
            C.add(f'arch_{nm}_{tag}', [('S', a, b) for a, b in arc(cx, RW, r, -30, 210, 110)], ext=(0.04, 0.04))
    # ---------------- rocker
    C.add('rocker', S((-1.025, 0.262), (0.915, 0.262)))
    # ---------------- DLO
    lower = S((0.992, 1.000), (0.80, 0.992), (0.5, 0.988), (0.2, 0.987), (-0.1, 0.988), (-0.32, 0.990), (-0.52, 0.998),
              (-0.78, 1.012), (-1.01, 1.035), (-1.15, 1.058), (-1.36, 1.090), (-1.45, 1.106), (-1.515, 1.127))
    upper = S((-1.515, 1.127), (-1.45, 1.158), (-1.39, 1.188), (-1.27, 1.237), (-1.15, 1.279), (-1.03, 1.309),
              (-0.906, 1.334), (-0.784, 1.346), (-0.66, 1.354), (-0.516, 1.358), (-0.32, 1.356), (-0.2, 1.347),
              (0.0, 1.330), (0.2, 1.295), (0.4, 1.243), (0.5, 1.212), (0.6, 1.176), (0.7, 1.137), (0.8, 1.094),
              (0.9, 1.047), (0.992, 1.000))
    C.add('dlo', lower, upper, closed=True)
    C.add('sail_div', S((0.848, 0.975), (0.795, 1.115)))
    C.add('bp_front', S((-0.212, 0.975), (-0.288, 1.37)))
    C.add('bp_rear', S((-0.385, 0.975), (-0.412, 1.375)))
    C.add('rd_bar_f', S((-1.003, 1.015), (-1.024, 1.33)))
    C.add('rd_bar_r', S((-1.045, 1.02), (-1.064, 1.325)))
    C.add('cp_front', S((-1.165, 1.04), (-1.176, 1.29)))
    # ---------------- door cuts
    C.add('door_f', S((0.857, 1.0), (0.875, 0.85), (0.88, 0.70), (0.868, 0.50), (0.845, 0.35), (0.818, 0.25)))
    C.add('door_b', S((-0.252, 0.25), (-0.24, 0.4), (-0.235, 0.6), (-0.245, 0.8), (-0.268, 0.99), (-0.30, 1.17), (-0.343, 1.375)))
    C.add('door_r', S((-1.262, 1.255), (-1.33, 1.085), (-1.375, 1.03), (-1.385, 0.933), (-1.363, 0.836), (-1.338, 0.77), (-1.318, 0.675)))
    C.add('fuel', [('S', a, b) for a, b in rrect(-1.745, 0.93, 0.25, 0.145, 0.04, 7, skew=-0.12)], closed=True)
    # ---------------- front band: upper slit + lamp unit
    C.add('fband',
          F((0, 0.625), (0.2, 0.628), (0.34, 0.640), (0.45, 0.645), (0.60, 0.658), (0.70, 0.685)) + S((1.93, 0.713), (1.74, 0.788), (1.642, 0.836)),
          S((1.642, 0.836), (1.80, 0.822)) + F((0.74, 0.822), (0.67, 0.806), (0.56, 0.786), (0.50, 0.775)),
          F((0.50, 0.775), (0.478, 0.735), (0.42, 0.692), (0.34, 0.672), (0.2, 0.676), (0, 0.674)), ext=(M, M))
    C.add('lamp_div', F((0.35, 0.60), (0.35, 0.72)), smooth=False)
    C.add('fender_bumper', S((1.50, 0.63), (1.572, 0.715), (1.66, 0.752), (1.765, 0.792)))
    # ---------------- bonnet
    C.add('hood_side', T((1.20, 0.722), (1.30, 0.745), (1.44, 0.757), (1.65, 0.75), (1.81, 0.722), (1.90, 0.700)),
          ['lin'] + T((1.90, 0.700)) + F((0.645, 0.783)))
    C.add('hood_front', F((0, 0.764), (0.2, 0.765), (0.35, 0.767), (0.47, 0.771), (0.53, 0.770)), ext=(M, 0))
    C.add('hood_rear', T((1.30, 0), (1.29, 0.25), (1.262, 0.5), (1.222, 0.70), (1.21, 0.765)), ext=(M, 0))
    # ---------------- windscreen glass
    C.add('ws', T((1.345, 0), (1.335, 0.25), (1.30, 0.5), (1.268, 0.64), (1.245, 0.682), (1.20, 0.688), (1.0, 0.668),
                  (0.7, 0.635), (0.45, 0.605), (0.33, 0.588), (0.292, 0.565), (0.280, 0.5), (0.276, 0.3), (0.28, 0)), ext=(M, M))
    C.add('cowl_end', T((1.262, 0.668), (1.212, 0.745)), smooth=False)
    C.add('a_joint', T((1.228, 0.728),) + S((0.975, 1.008)), smooth=False)
    # ---------------- roof
    C.add('ditch', T((0.37, 0.565), (0.30, 0.580), (0.0, 0.575), (-0.5, 0.562), (-1.0, 0.545), (-1.25, 0.537), (-1.32, 0.52)))
    # ---------------- tailgate
    C.add('tg', T((-1.255, 0), (-1.258, 0.3), (-1.268, 0.47), (-1.285, 0.525), (-1.34, 0.548), (-1.6, 0.56), (-1.9, 0.575), (-2.1, 0.585))
          + R((0.578, 1.05), (0.56, 0.95), (0.548, 0.85), (0.546, 0.76), (0.53, 0.712), (0.49, 0.696), (0.3, 0.694), (0, 0.694)), ext=(M, M))
    C.add('rglass', T((-1.30, 0), (-1.303, 0.3), (-1.313, 0.44), (-1.33, 0.495), (-1.38, 0.513), (-1.6, 0.522), (-1.9, 0.535),
                      (-2.08, 0.546), (-2.13, 0.535), (-2.155, 0.49), (-2.165, 0.3), (-2.17, 0)), ext=(M, M))
    C.add('tg_black', R((0, 0.889), (0.3, 0.889), (0.56, 0.889)), ext=(M, 0))
    # ---------------- rear lamp cluster on the body (outside the tailgate)
    C.add('lamp_r',
          R((0.565, 1.068),) + S((-2.18, 1.08), (-2.12, 1.006), (-2.077, 0.897), (-2.052, 0.812), (-2.034, 0.715)),
          S((-2.034, 0.715), (-2.068, 0.745), (-2.10, 0.81), (-2.155, 0.872)) + R((0.715, 0.883), (0.62, 0.887), (0.535, 0.889)))
    C.add('quarter_bumper', S((-1.575, 0.66), (-1.62, 0.74), (-1.8, 0.786), (-2.078, 0.85)))
    # ---------------- rear lower black
    C.add('rb_black', R((0, 0.532), (0.30, 0.532), (0.40, 0.47), (0.50, 0.435), (0.65, 0.43)) + S((-2.13, 0.425), (-2.035, 0.39)),
          S((-2.035, 0.39), (-2.13, 0.35)) + R((0.65, 0.34), (0.40, 0.33), (0, 0.325)), ext=(M, M))
    # ---------------- front lower grille opening with corner intakes
    C.add('lgrille', F((0, 0.392), (0.30, 0.392), (0.48, 0.385), (0.60, 0.365)) + S((2.07, 0.35), (1.915, 0.30)),
          S((1.915, 0.30), (2.0, 0.28), (2.1, 0.268)) + F((0.50, 0.258), (0.30, 0.252), (0, 0.252)), ext=(M, M))
    return C


SEEDS = [
    ('hood', 'T', 1.7, 0.3), ('cowl', 'T', 1.318, 0.3), ('ws', 'T', 0.8, 0.3), ('roof', 'T', -0.5, 0.3),
    ('rear_glass', 'T', -1.7, 0.3), ('tg_black', 'R', 0.3, 0.99), ('tg_lower', 'R', 0.3, 0.8),
    ('r_bumper', 'R', 0.3, 0.6), ('rb_black', 'R', 0.2, 0.45), ('lamp_r', 'S', -2.10, 0.95),
    ('side_outer', 'S', -1.52, 0.98), ('fuel_lid', 'S', -1.745, 0.93), ('rear_door', 'S', -0.8, 0.7),
    ('front_door', 'S', 0.3, 0.7), ('fender', 'S', 1.2, 0.86), ('f_bumper', 'F', 0.3, 0.5),
    ('lamp_f', 'F', 0.6, 0.70), ('slit', 'F', 0.15, 0.65), ('f_brow', 'F', 0.2, 0.70), ('lgrille', 'F', 0.2, 0.32), ('sill', 'S', 0.0, 0.22),
    ('arch_f', 'S', XF, 0.55), ('arch_r', 'S', XR_, 0.55),
    ('mould_f_fender', 'S', XF + 0.40 * math.cos(math.radians(130)), RW + 0.40 * math.sin(math.radians(130))),
    ('mould_f_bumper', 'S', XF + 0.40 * math.cos(math.radians(20)), RW + 0.40 * math.sin(math.radians(20))),
    ('mould_r_door', 'S', XR_ + 0.40 * math.cos(math.radians(30)), RW + 0.40 * math.sin(math.radians(30))),
    ('mould_r_quarter', 'S', XR_ + 0.40 * math.cos(math.radians(95)), RW + 0.40 * math.sin(math.radians(95))),
    ('mould_r_bumper', 'S', XR_ + 0.40 * math.cos(math.radians(150)), RW + 0.40 * math.sin(math.radians(150))),
    ('sail', 'S', 0.9, 1.02), ('fd_glass', 'S', 0.3, 1.1), ('bp_f', 'S', -0.275, 1.1), ('bp_r', 'S', -0.36, 1.1),
    ('rd_glass', 'S', -0.7, 1.15), ('rd_bar', 'S', -1.036, 1.15), ('rq_glass', 'S', -1.11, 1.15),
    ('cp_door', 'S', -1.22, 1.15), ('cp_body', 'S', -1.4, 1.135),
]


def build_faces(sk, verbose=True):
    C = build_cuts(sk)
    m = C.m
    outer = sg.box(-m, 0, sk.A1 + m, sk.V1 + m)
    faces = core.subdivide(outer, list(C.lines.values()))
    named = {}
    used = set()
    for name, vw, a, b in SEEDS:
        us = sk.lift(vw, [(a, b)])
        if np.isnan(us[0, 0]):
            print('seed miss', name); continue
        pt = sk.chart(us)[0]
        try:
            i = core.face_at(faces, pt)
        except ValueError:
            print('no face for', name); continue
        if i in used:
            other = [k for k, v in named.items() if v is faces[i]]
            print(f'!! seed {name} falls in face already named {other}')
            continue
        used.add(i); named[name] = faces[i]
    rest = [f for i, f in enumerate(faces) if i not in used and f.area > 5e-4]
    if verbose:
        print(f'faces: {len(faces)} named {len(named)} unnamed {len(rest)}')
        for f in rest:
            c = f.representative_point()
            us = sk.unchart(np.array([[c.x, c.y]])); P = sk.P(np.clip(us, 0, 1))[0]
            print('   unnamed face area %.4f at car (%.3f, %.3f, %.3f)' % (f.area, P[0], P[1], P[2]))
    return C, named, rest
