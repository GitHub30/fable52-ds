"""Lamp units: front hammerhead lamps, rear light bar, lenses by contract material."""
import numpy as np, math
import shapely, shapely.geometry as sg, shapely.ops as so
import core, panels, prim
from panels import Part, join, sheet, panel, polys_of
from body import S, T, F, R


def ribbon(sk, spec, width, name, mat, group='Details', depth=0.0, step=0.01, taper=None, raised=0.0):
    """Ribbon of given width following a path on the skin, offset inward by depth; slightly crowned if raised."""
    P, N, av = sk.path(spec, step)
    t = np.gradient(P, axis=0); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    b = np.cross(N, t); b /= np.maximum(np.linalg.norm(b, axis=1, keepdims=True), 1e-12)
    n = len(P)
    w = np.full(n, width) if taper is None else width * np.interp(np.linspace(0, 1, n), [0, 0.12, 0.88, 1], [taper, 1, 1, taper])
    c = P - N * depth
    rows = [c + b * (w / 2)[:, None], c + N * raised, c - b * (w / 2)[:, None]] if raised else [c + b * (w / 2)[:, None], c - b * (w / 2)[:, None]]
    m = len(rows)
    V = np.stack(rows, 1).reshape(-1, 3)
    Fc = prim.grid_faces(n, m)
    Nn = np.repeat(N, m, axis=0)
    fn = np.cross(V[Fc[:, 1]] - V[Fc[:, 0]], V[Fc[:, 2]] - V[Fc[:, 0]])
    if ((fn * Nn[Fc[:, 0]]).sum(1) < 0).mean() > 0.5: Fc = Fc[:, ::-1]
    if raised: Nn = prim.smooth_normals(V, Fc)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    uv = np.stack([np.repeat(d, m), np.tile(np.linspace(0, width, m), n)], -1)
    return Part(name, V, Nn, Fc, uv, mat, group)


def recess(sk, face, name, depth, mat_floor, mat_wall, gap=0.0012, h=0.04, hb=0.025, floor=True):
    """Recessed pocket: floor sheet at depth plus walls from the surface edge down."""
    out = []
    p, fl = panel(sk, face, name, gap=gap, bevel=0.0, depth=depth, flange=True, mat=mat_wall, group='Details', h=0.2, hb=hb)
    if fl is not None:
        fl.N = -fl.N; fl.F = fl.F[:, ::-1]; fl.name = name + '_wall'; fl.uv = np.zeros((len(fl.P), 2)); out.append(fl)
    if floor:
        s = sheet(sk, face.buffer(-gap + 0.0006), name + '_floor', depth=depth, h=h, hb=hb, mat=mat_floor, refine=0)
        if s is not None: out.append(s)
    return out


def front_lamp(sk, faces):
    """Left front lamp unit.  Returns parts (left side only; caller mirrors)."""
    f = faces['lamp_f']
    parts = []
    # clear cover, flush with the body
    cov = sheet(sk, f.buffer(-0.0015), 'lampf_cover', depth=-0.0003, h=0.03, hb=0.02, mat='glass_clear', group='Glass', refine=2)
    parts.append(cov)
    # housing tub with walls
    parts += recess(sk, f, 'lampf_tub', 0.040, 'lamp_housing', 'lamp_housing', hb=0.02, h=0.03)
    inner = f.buffer(-0.006)
    # light-guide strip along the top edge (DRL) and the lower outer branch (turn signal)
    top = F((0.505, 0.762), (0.56, 0.773), (0.67, 0.794), (0.735, 0.809)) + S((1.81, 0.812), (1.70, 0.824))
    low = S((1.70, 0.812), (1.76, 0.787), (1.85, 0.748), (1.93, 0.722)) + F((0.69, 0.697))
    for nm, spec, mat, wdt in (('drl', top, 'lens_clear', 0.011), ('turn', low, 'lens_amber', 0.010)):
        parts.append(ribbon(sk, spec, wdt, f'lampf_{nm}', mat, 'Glass', depth=0.007, raised=0.002, taper=0.5))
        parts.append(ribbon(sk, spec, wdt + 0.007, f'lampf_{nm}_bezel', 'chrome', 'Details', depth=0.011, taper=0.5))
        parts.append(ribbon(sk, spec, wdt + 0.016, f'lampf_{nm}_shelf', 'black_gloss', 'Details', depth=0.016, taper=0.5))
    # Bi-beam projector: lens dome, chrome bezel, dark shroud
    P0, N0, _ = sk.pt('F', 0.635, 0.712)
    c = P0 - N0 * 0.030
    ax = N0 / np.linalg.norm(N0)
    ea = np.cross(ax, [0, 0, 1.0]); ea /= np.linalg.norm(ea); eb = np.cross(ax, ea)
    def dome(c, r, hgt, name, mat, group, n=20, m=6):
        rows = []
        for k in range(m + 1):
            a = math.pi / 2 * k / m
            rows.append(prim.ellipse_loop(c + ax * hgt * math.sin(a), ea, eb, r * math.cos(a) + 1e-5, r * math.cos(a) + 1e-5, n))
        return prim.loft(rows, name, mat, group, closed=True, caps=False, angle=80)
    parts.append(dome(c, 0.021, 0.012, 'lampf_proj', 'lens_clear', 'Glass'))
    ring = [prim.ellipse_loop(c + ax * d, ea, eb, r, r, 20) for d, r in ((-0.012, 0.021), (0.0, 0.0215), (0.004, 0.026), (0.006, 0.031), (0.0, 0.034), (-0.014, 0.036))]
    parts.append(prim.loft(ring, 'lampf_proj_bezel', 'chrome', 'Details', closed=True, caps=False, angle=50))
    # second, smaller module inboard (high-beam assist) and the LED row in the inner wedge
    P1, N1, _ = sk.pt('F', 0.555, 0.695)
    c1 = P1 - N1 * 0.030
    parts.append(dome(c1, 0.013, 0.008, 'lampf_proj2', 'lens_clear', 'Glass', n=14, m=4))
    ring = [prim.ellipse_loop(c1 + ax * d, ea, eb, r, r, 14) for d, r in ((-0.008, 0.013), (0.0, 0.0135), (0.004, 0.018), (0.0, 0.021), (-0.012, 0.022))]
    parts.append(prim.loft(ring, 'lampf_proj2_bezel', 'chrome', 'Details', closed=True, caps=False, angle=50))
    led = F((0.385, 0.661), (0.44, 0.662), (0.50, 0.668))
    parts.append(ribbon(sk, led, 0.010, 'lampf_ledrow', 'lens_clear', 'Glass', depth=0.012, raised=0.0015, taper=0.6))
    parts.append(ribbon(sk, led, 0.018, 'lampf_ledrow_bezel', 'led_dark', 'Details', depth=0.016, taper=0.6))
    return parts


def rear_lamps(sk, faces):
    """Left half of the rear light bar and cluster."""
    parts = []
    blk = so.unary_union([faces['tg_black'], faces['lamp_r']])
    box = panels.chart_box(sk)
    def reg(view, pts): return sk.region(view, pts)
    # full-width red bar (thin at the centre, taller in the corner cluster) + wrap-around wedge on the side
    bar = reg('R', [(0.0, 0.936), (0.40, 0.936), (0.545, 0.931), (0.60, 0.927), (0.70, 0.928), (0.73, 0.94), (0.725, 0.972),
                    (0.60, 0.975), (0.545, 0.972), (0.40, 0.966), (0.0, 0.966)])
    wedge = reg('S', [(-2.262, 0.983), (-2.19, 0.979), (-2.105, 0.962), (-2.19, 0.943), (-2.262, 0.932)])
    red = so.unary_union([bar, wedge]).intersection(blk).buffer(-0.0008)
    tgc = faces['tg'] if 'tg' in faces else None
    # split at the tailgate edge so that the gap stays visible
    red_tg = red.intersection(faces['tg_black'].buffer(-0.002)); red_cl = red.intersection(faces['lamp_r'].buffer(-0.002))
    for nm, g in (('bar_tg', red_tg), ('bar_cl', red_cl)):
        s = sheet(sk, g, 'lampr_' + nm, depth=-0.0022, h=0.03, hb=0.02, mat='lens_red', group='Glass', refine=1)
        if s is not None: parts.append(s)
        s = sheet(sk, g.buffer(0.003), 'lampr_' + nm + '_base', depth=-0.0008, h=0.05, hb=0.025, mat='reflector_red', refine=0)
        if s is not None: parts.append(s)
    # lower band of the cluster: reversing lamp (inboard, clear) and turn signal (outboard, amber)
    band = reg('R', [(0.55, 0.893), (0.72, 0.893), (0.735, 0.924), (0.55, 0.924)]).intersection(faces['lamp_r'].buffer(-0.004))
    split = reg('R', [(0.50, 0.85), (0.615, 0.85), (0.615, 0.95), (0.50, 0.95)])
    rev = band.intersection(split).buffer(-0.001); trn = band.difference(split).buffer(-0.001)
    sidew = reg('S', [(-2.20, 0.926), (-2.115, 0.948), (-2.085, 0.90), (-2.17, 0.885)]).intersection(faces['lamp_r'].buffer(-0.004))
    for nm, g, mat in (('rev', rev, 'lens_clear'), ('turn', trn, 'lens_amber')):
        s = sheet(sk, g, 'lampr_' + nm, depth=-0.0018, h=0.03, hb=0.02, mat=mat, group='Glass', refine=1)
        if s is not None: parts.append(s)
        s = sheet(sk, g.buffer(0.002), 'lampr_' + nm + '_base', depth=-0.0006, h=0.05, hb=0.025, mat='reflector', refine=0)
        if s is not None: parts.append(s)
    # high-mount stop lamp under the spoiler lip
    hm = reg('R', [(0.0, 1.050), (0.15, 1.050), (0.165, 1.057), (0.15, 1.064), (0.0, 1.064)]).intersection(faces['tg_black'])
    s = sheet(sk, hm, 'lampr_hmsl', depth=-0.0015, h=0.03, hb=0.02, mat='lens_red', group='Glass', refine=0)
    if s is not None: parts.append(s)
    # reflex reflectors in the lower black bumper insert (opaque)
    rf = reg('R', [(0.37, 0.402), (0.55, 0.400), (0.565, 0.412), (0.55, 0.424), (0.37, 0.422)]).intersection(faces['rb_black'])
    s = sheet(sk, rf, 'reflex_r', depth=-0.004, h=0.03, hb=0.02, mat='reflex_red', refine=0)
    if s is not None: parts.append(s)
    return parts
