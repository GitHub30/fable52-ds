"""Cut lines and faces of the outer skin (left half), in chart space - kei super-height wagon."""
import numpy as np, math
import shapely, shapely.geometry as sg, shapely.ops as so
import surf, core
from core import catmull, arc, rrect

XF, XR_, RW = surf.X_FA, surf.X_RA, surf.R_WHEEL
R_OPEN = 0.345
Z_BELT = 1.145          # side glass bottom
Z_DTOP = 1.695          # top of the door frames / side glass region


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
        """spec: [(view, a, b), ...] -> chart polyline.  Keys of one view are splined in that view."""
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


def rr(cx, cz, w, h, r, n=6, skew=0.0):
    return [(float(a), float(b)) for a, b in rrect(cx, cz, w, h, r, n, skew)]


def half_rr(view, cz, hw, hh, r, n=6):
    """Right half (y >= 0) of a rounded rectangle centred on the car's centreline, open at y = 0 (to be extended across)."""
    pts = [(0.0, cz + hh / 2)]
    for k in range(n + 1):
        a = math.radians(90 - 90 * k / n); pts.append((hw / 2 - r + r * math.cos(a), cz + hh / 2 - r + r * math.sin(a)))
    for k in range(n + 1):
        a = math.radians(0 - 90 * k / n); pts.append((hw / 2 - r + r * math.cos(a), cz - hh / 2 + r + r * math.sin(a)))
    pts.append((0.0, cz - hh / 2))
    return [(view, float(a), float(b)) for a, b in pts]


def build_cuts(sk):
    C = Cuts(sk); M = 0.09
    # ---------------- wheel arches
    for nm, cx in (('f', XF), ('r', XR_)):
        C.add(f'arch_{nm}', [('S', a, b) for a, b in arc(cx, RW, R_OPEN, -32, 212, 120)], ext=(0.04, 0.04))
    # ---------------- rocker (sill below is black)
    C.add('rocker', S((XR_ + 0.30, 0.207), (0.0, 0.205), (XF - 0.30, 0.207)), ext=(0.03, 0.03))
    # ---------------- side glass region (DLO): one outline, pillars split it
    C.add('dlo', S((1.06, Z_BELT), (0.5, Z_BELT), (0.0, Z_BELT), (-0.5, Z_BELT), (-1.0, Z_BELT)),
          ['lin'] + S((-1.0, Z_BELT), (-1.0, 1.205)),
          S((-1.0, 1.205), (-1.20, 1.205), (-1.30, 1.207), (-1.345, 1.217), (-1.378, 1.240), (-1.393, 1.28)),
          S((-1.393, 1.28), (-1.395, 1.45), (-1.393, 1.60)),
          S((-1.393, 1.60), (-1.38, 1.635), (-1.35, 1.652), (-1.30, 1.656), (-1.10, 1.656), (-1.0, 1.656)),
          ['lin'] + S((-1.0, 1.656), (-1.0, Z_DTOP)),
          ['lin'] + S((-1.0, Z_DTOP), (-0.5, Z_DTOP), (0.0, Z_DTOP), (0.4, Z_DTOP), (0.645, Z_DTOP)), smooth=False)
    # pillars inside the DLO (lines run past the outline)
    C.add('ap_rear', S((1.00, Z_BELT - 0.03), (0.618, Z_DTOP + 0.006)), smooth=False)        # A-pillar black band rear edge
    C.add('sash_f', S((0.775, Z_BELT - 0.03), (0.528, Z_DTOP + 0.03)), smooth=False)        # door sash bar
    C.add('sash_r', S((0.705, Z_BELT - 0.03), (0.462, Z_DTOP + 0.03)), smooth=False)
    C.add('bp_f', S((0.0, Z_BELT - 0.03), (0.0, Z_DTOP + 0.03)), smooth=False)
    C.add('bp_r', S((-0.205, Z_BELT - 0.03), (-0.205, Z_DTOP + 0.03)), smooth=False)
    C.add('cp_f', S((-0.875, Z_BELT - 0.03), (-0.875, Z_DTOP + 0.03)), smooth=False)
    C.add('cp_r', S((-1.0, 1.19), (-1.0, 1.67)), smooth=False)
    # ---------------- door cuts
    C.add('door_f', S((0.836, 0.215), (0.852, 0.30), (0.862, 0.55), (0.862, 0.90), (0.866, 1.10), (0.87, Z_BELT + 0.03)), ext=(0.02, 0.10))
    C.add('door_m', S((-0.10, 0.215), (-0.10, Z_BELT + 0.03)), smooth=False, ext=(0.02, 0))
    C.add('door_s', S((-0.99, Z_BELT - 0.01), (-0.993, 1.00), (-0.998, 0.80)),
          S((-0.998, 0.80), (-0.985, 0.70), (-0.955, 0.60), (-0.925, 0.50), (-0.905, 0.40), (-0.898, 0.30), (-0.896, 0.215)), smooth=True, ext=(0.03, 0.02))
    C.add('fuel', [('S', a, b) for a, b in rrect(-1.48, 0.985, 0.155, 0.115, 0.03, 6)], closed=True)
    C.add('rail', [('S', a, b) for a, b in rrect(-1.305, 0.725, 0.55, 0.021, 0.009, 4)], closed=True)
    # ---------------- bonnet
    C.add('hood_edge', F((0.0, 0.958), (0.30, 0.959), (0.37, 0.962), (0.41, 0.975), (0.45, 0.986), (0.60, 0.990), (0.68, 0.991)) +
          S((1.58, 0.992), (1.45, 0.993), (1.30, 0.996), (1.22, 1.003), (1.16, 1.03), (1.12, 1.075), (1.10, 1.12), (1.09, 1.16)), ext=(M, 0.25))
    C.add('cowl_f', T((1.188, 0.0), (1.188, 0.4), (1.184, 0.6), (1.17, 0.70)), ext=(M, 0.65))
    C.add('ws_bot', T((1.162, 0.0), (1.162, 0.4), (1.158, 0.6), (1.148, 0.68)), ext=(M, 0.65))
    # windscreen side edge (front edge of the black A-pillar band); lines from the cowl to the roof
    C.add('ap_front', T((1.172, 0.60)) + S((1.035, Z_BELT + 0.005), (0.86, 1.40), (0.72, 1.62), (0.66, Z_DTOP)), smooth=False, ext=(0.03, 0.06))
    C.add('ws_top', T((0.68, 0.0), (0.68, 0.4), (0.675, 0.52), (0.66, 0.60)), ext=(M, 0.06))
    # ---------------- front face: lamps, grille panel, upper bumper, lower black panel
    C.add('lamp_f', F((0.432, 1.02), (0.418, 0.975), (0.415, 0.90), (0.416, 0.83), (0.425, 0.805), (0.45, 0.792), (0.55, 0.789),
                      (0.64, 0.790), (0.68, 0.796)) + S((1.60, 0.80), (1.555, 0.82), (1.545, 0.88), (1.552, 0.95), (1.56, 1.02)), smooth=True)
    C.add('grille_bot', F((0.0, 0.774), (0.30, 0.774), (0.41, 0.776), (0.445, 0.80)), ext=(M, 0.0))
    C.add('bump_up', F((0.445, 0.80), (0.428, 0.785), (0.432, 0.75), (0.425, 0.70), (0.41, 0.655), (0.385, 0.618), (0.35, 0.598), (0.25, 0.594), (0.0, 0.594)), ext=(0.012, M))
    C.add('f_slot', half_rr('F', 0.66, 0.74, 0.07, 0.033), smooth=True, ext=(M, M))
    C.add('f_lower', half_rr('F', 0.402, 1.26, 0.225, 0.055, 7), smooth=True, ext=(M, M))
    C.add('fb_side', S((1.62, 0.79), (1.60, 0.72), (1.575, 0.65), (1.54, 0.585), (1.50, 0.54)), ext=(0.02, 0.06))
    # ---------------- tailgate, rear glass, rear lamps, rear bumper
    C.add('tg', R((0.0, 1.728), (0.40, 1.728), (0.52, 1.724), (0.57, 1.712), (0.592, 1.69), (0.597, 1.65), (0.598, 1.50), (0.597, 1.25), (0.596, 1.00),
                  (0.594, 0.80), (0.582, 0.64), (0.545, 0.53), (0.48, 0.46), (0.40, 0.428), (0.25, 0.420), (0.0, 0.420)), ext=(M, M))
    C.add('rg_bot', R((0.0, 1.165), (0.40, 1.165), (0.62, 1.165)), ext=(M, 0.0))
    C.add('rg_top', R((0.0, 1.70), (0.40, 1.70), (0.64, 1.70)), ext=(M, 0.0))
    C.add('rglass', half_rr('R', 1.43, 1.13, 0.50, 0.035), smooth=True, ext=(M, M))
    C.add('lamp_r', R((0.585, 1.195), (0.612, 1.212), (0.635, 1.235), (0.66, 1.262), (0.69, 1.276)) +
          S((-1.612, 1.27), (-1.605, 1.20), (-1.600, 1.00), (-1.605, 0.85), (-1.62, 0.79)) + R((0.68, 0.783), (0.62, 0.784), (0.585, 0.786)))
    C.add('rb_top', S((-1.62, 0.79), (-1.595, 0.73), (-1.565, 0.67), (-1.53, 0.61), (-1.50, 0.57)), ext=(0.0, 0.06))
    return C


SEEDS = [
    ('hood', 'T', 1.45, 0.3), ('cowl', 'T', 1.175, 0.3), ('ws', 'T', 0.9, 0.3), ('roof', 'T', -0.5, 0.3),
    ('tg_spoiler', 'R', 0.3, 1.714), ('tg_black', 'R', 0.3, 1.172), ('rglass', 'R', 0.3, 1.45), ('tailgate', 'R', 0.3, 0.8),
    ('r_bumper', 'R', 0.3, 0.32), ('lamp_r', 'R', 0.65, 1.0),
    ('fuel_lid', 'S', -1.48, 0.985), ('rail', 'S', -1.305, 0.725), ('slide_door', 'S', -0.5, 0.7),
    ('front_door', 'S', 0.4, 0.7), ('fender', 'S', 1.1, 0.8), ('f_bumper', 'F', 0.55, 0.55),
    ('lamp_f', 'F', 0.55, 0.88), ('f_grille', 'F', 0.2, 0.87), ('f_panel', 'F', 0.2, 0.74), ('f_slot', 'F', 0.2, 0.66),
    ('f_lower', 'F', 0.2, 0.40), ('sill', 'S', 0.0, 0.19),
    ('arch_f', 'S', XF, 0.45), ('arch_r', 'S', XR_, 0.45),
    ('apillar', 'S', 0.87, 1.35), ('fq_glass', 'S', 0.78, 1.30), ('sash', 'S', 0.645, 1.35), ('fd_glass', 'S', 0.25, 1.40),
    ('bpillar', 'S', -0.10, 1.40), ('rd_glass', 'S', -0.5, 1.40), ('cpillar', 'S', -0.94, 1.40),
    ('rq_glass', 'S', -1.2, 1.40),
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
    # merge every unnamed face into the named neighbour it shares the longest boundary with
    rest = []
    for i, f in enumerate(faces):
        if i in used: continue
        best, bl = None, 0.0
        for k, g in named.items():
            L = f.boundary.intersection(g.buffer(1e-6)).length
            if L > bl: best, bl = k, L
        if best is None or bl < 1e-4:
            if f.area > 5e-5: rest.append(f)
            continue
        if verbose and f.area > 2e-4:
            c = f.representative_point(); P = sk.P(np.clip(sk.unchart(np.array([[c.x, c.y]])), 0, 1))[0]
            print('   merged face area %.5f at car (%.3f, %.3f, %.3f) into %s' % (f.area, P[0], P[1], P[2], best))
        u = so.unary_union([named[best], f.buffer(1e-7)]).buffer(-1e-7)
        if u.geom_type != 'Polygon': u = max(u.geoms, key=lambda g: g.area)
        named[best] = u
    if verbose:
        print(f'faces: {len(faces)} named {len(named)} unnamed {len(rest)}')
        for f in rest:
            c = f.representative_point()
            us = sk.unchart(np.array([[c.x, c.y]])); P = sk.P(np.clip(us, 0, 1))[0]
            print('   unnamed face area %.5f at car (%.3f, %.3f, %.3f)' % (f.area, P[0], P[1], P[2]))
    return C, named, rest
