"""Lamp units of the kei: round-ring LED headlamps with projector and amber corner turn signal; vertical rear lamps."""
import numpy as np, math
import shapely, shapely.geometry as sg, shapely.ops as so
import core, panels, prim
from panels import Part, join, sheet, panel, polys_of


def _n(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def recess(sk, face, name, depth, mat_floor, mat_wall, gap=0.0012, h=0.04, hb=0.02, floor=True, group='Details'):
    """Recessed pocket: floor sheet at depth plus walls from the surface edge down."""
    out = []
    p, fl = panel(sk, face, name, gap=gap, bevel=0.0, depth=depth, flange=True, mat=mat_wall, group=group, h=0.2, hb=hb)
    if fl is not None:
        fl.N = -fl.N; fl.F = fl.F[:, ::-1]; fl.name = name + '_wall'; fl.uv = np.zeros((len(fl.P), 2)); out.append(fl)
    if floor:
        s = sheet(sk, face.buffer(-gap + 0.0006), name + '_floor', depth=depth, h=h, hb=hb, mat=mat_floor, refine=0, group=group)
        if s is not None: out.append(s)
    return out


def frame_at(sk, view, a, b):
    P, N, _ = sk.pt(view, a, b)
    ax = _n(N)
    ea = _n(np.cross([0, 0, 1.0], ax)) if abs(ax[2]) < 0.9 else np.array([0, 1.0, 0])
    eb = _n(np.cross(ax, ea))
    return P, ax, ea, eb


def torus(c, ax, ea, eb, R, r, n=48, m=10, name='torus', mat='lens_clear', group='Glass', a0=0.0, a1=360.0, squash=1.0):
    full = abs(a1 - a0 - 360) < 1e-6
    th = np.radians(np.linspace(a0, a1, n + (0 if full else 1), endpoint=not full))
    ph = np.linspace(0, 2 * math.pi, m, endpoint=False)
    rows = []
    for t in th:
        rad = math.cos(t) * ea + math.sin(t) * eb
        rows.append(c + R * rad + r * (np.cos(ph)[:, None] * rad + squash * np.sin(ph)[:, None] * ax))
    P = np.array(rows).reshape(-1, 3)
    F = prim.grid_faces(len(th), m, wrap_u=full, wrap_v=True)
    cen = np.repeat(np.array([c + R * (math.cos(t) * ea + math.sin(t) * eb) for t in th]), m, axis=0)
    N = _n(P - cen)
    fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    if ((fn * N[F[:, 0]]).sum(1) < 0).mean() > 0.5: F = F[:, ::-1]
    return Part(name, P, N, F, None, mat, group)


def dome(c, ax, ea, eb, r, hgt, name, mat, group, n=24, m=6):
    rows = []
    for k in range(m + 1):
        a = math.pi / 2 * k / m
        rows.append(prim.ellipse_loop(c + ax * hgt * math.sin(a), ea, eb, r * math.cos(a) + 1e-5, r * math.cos(a) + 1e-5, n))
    return prim.loft(rows, name, mat, group, closed=True, caps=False, angle=80)


def cone_ring(c, ax, ea, eb, prof, name, mat, group='Details', n=40):
    """Lofted ring from (depth along ax, radius) profile pairs."""
    rows = [prim.ellipse_loop(c + ax * d, ea, eb, r, r, n) for d, r in prof]
    return prim.loft(rows, name, mat, group, closed=True, caps=False, angle=50)


def front_lamp(sk, faces):
    """Left front lamp unit (caller mirrors)."""
    f = faces['lamp_f']
    parts = []
    cov = sheet(sk, f.buffer(-0.0015), 'lampf_cover', depth=-0.0004, h=0.03, hb=0.012, mat='glass_clear', group='Glass', refine=2)
    parts.append(cov)
    parts += recess(sk, f, 'lampf_tub', 0.060, 'lamp_housing', 'lamp_housing', hb=0.012, h=0.03)
    # inner black bezel plate with the round opening, 18 mm behind the cover
    P0, ax, ea, eb = frame_at(sk, 'F', 0.548, 0.888)
    c = P0 - ax * 0.034
    plate = f.buffer(-0.010)
    pl = sheet(sk, plate, 'lampf_bezel', depth=0.020, h=0.02, hb=0.01, mat='black_gloss', refine=0)
    if pl is not None:
        # cut the round opening out of the bezel plate (drop triangles inside the ring)
        cen = pl.P[pl.F].mean(1); d = cen - P0
        rr = np.hypot(d @ ea, d @ eb)
        pl.F = pl.F[rr > 0.088]
        parts.append(pl)
    # chrome reflector cup behind the ring
    parts.append(cone_ring(c, ax, ea, eb, [(0.014, 0.090), (0.004, 0.086), (-0.012, 0.070), (-0.022, 0.045), (-0.026, 0.036)], 'lampf_cup', 'reflector'))
    # LED ring light guide (DRL / position) - the white ring of the reference
    parts.append(torus(c + ax * 0.004, ax, ea, eb, 0.076, 0.0075, 64, 10, 'lampf_ring', 'lens_clear', 'Glass', squash=0.8))
    parts.append(torus(c - ax * 0.002, ax, ea, eb, 0.076, 0.0115, 64, 8, 'lampf_ring_base', 'led_dark', 'Details', squash=0.5))
    # projector: dark shroud, chrome bezel and clear lens dome
    parts.append(cone_ring(c, ax, ea, eb, [(0.012, 0.050), (0.010, 0.046), (-0.004, 0.040), (-0.012, 0.036)], 'lampf_shroud', 'lamp_housing'))
    parts.append(cone_ring(c, ax, ea, eb, [(0.004, 0.036), (0.010, 0.0345), (0.012, 0.031), (0.010, 0.0285)], 'lampf_proj_bezel', 'chrome'))
    parts.append(dome(c + ax * 0.006, ax, ea, eb, 0.029, 0.014, 'lampf_proj', 'lens_clear', 'Glass', n=28, m=6))
    parts.append(prim.xform(prim.rbox((0, 0, 0), (0.018, 0.010, 0.004), 0.0015, 'lampf_led', 'led_dark'), R=np.stack([ea, eb, ax], 1), t=c + ax * 0.004 - eb * 0.052))
    # amber turn signal: vertical strip at the outer corner of the unit (wraps round the corner)
    turn = sk.region('F', [(0.640, 0.835), (0.672, 0.835), (0.676, 0.945), (0.642, 0.945)]).intersection(f.buffer(-0.008))
    s = sheet(sk, turn, 'lampf_turn', depth=0.012, h=0.02, hb=0.008, mat='lens_amber', group='Glass', refine=1)
    if s is not None: parts.append(s)
    s = sheet(sk, turn.buffer(0.002), 'lampf_turn_refl', depth=0.016, h=0.03, hb=0.01, mat='reflector_dim', refine=0)
    if s is not None: parts.append(s)
    return parts


def rear_lamps(sk, faces):
    """Left vertical rear lamp: housing, red tail/stop, amber turn, clear reverse; HMSL; reflex reflectors."""
    parts = []
    f = faces['lamp_r']
    # smoked outer shell flush with the body (opaque dark housing behind the lens pieces)
    s = sheet(sk, f.buffer(-0.0015), 'lampr_shell', depth=0.0, h=0.03, hb=0.012, mat='lamp_housing', refine=1)
    parts.append(s)
    band = lambda z0, z1: sk.region('R', [(0.56, z0), (0.80, z0), (0.80, z1), (0.56, z1)]).intersection(f.buffer(-0.007))
    elements = [('tail_hi', 1.112, 1.30, 'lens_red', 'reflector_red'), ('turn', 0.985, 1.098, 'lens_amber', 'reflector'),
                ('rev', 0.875, 0.972, 'lens_clear', 'reflector'), ('tail_lo', 0.805, 0.862, 'lens_red', 'reflector_red')]
    for nm, z0, z1, mat, base in elements:
        g = band(z0, z1)
        for pg in polys_of(g, 1e-5):
            s = sheet(sk, pg, 'lampr_' + nm, depth=-0.0030, h=0.02, hb=0.008, mat=mat, group='Glass', refine=1)
            if s is not None: parts.append(s)
            s = sheet(sk, pg.buffer(0.0025), 'lampr_' + nm + '_base', depth=-0.0012, h=0.03, hb=0.01, mat=base, refine=0)
            if s is not None: parts.append(s)
    # high-mount stop lamp on the spoiler
    hm = sk.region('R', [(0.0, 1.708), (0.115, 1.708), (0.125, 1.714), (0.115, 1.721), (0.0, 1.721)]).intersection(faces['tg_spoiler'].buffer(-0.002))
    s = sheet(sk, hm, 'lampr_hmsl', depth=-0.0025, h=0.02, hb=0.008, mat='lens_red', group='Glass', refine=0)
    if s is not None: parts.append(s)
    s = sheet(sk, hm.buffer(0.004), 'lampr_hmsl_base', depth=-0.0010, h=0.03, hb=0.01, mat='black_gloss', refine=0)
    if s is not None: parts.append(s)
    # reflex reflectors in the bumper (opaque)
    rf = sk.region('R', [(0.475, 0.292), (0.645, 0.292), (0.652, 0.306), (0.645, 0.320), (0.475, 0.320), (0.468, 0.306)])
    s = sheet(sk, rf, 'reflex_r', depth=-0.0035, h=0.02, hb=0.008, mat='reflex_red', refine=0)
    if s is not None: parts.append(s)
    return parts
