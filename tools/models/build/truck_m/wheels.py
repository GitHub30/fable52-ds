"""Wheels 225/80R17.5 on 17.5x6.00 six-stud steel discs (offset 132.5 mm, so the twin pair sits 0.265 apart).
Two meshes: 'Front' = disc dished OUTWARDS with a domed hub cap (front wheels and the inner rear twins),
'Rear' = disc dished INWARDS (deep dish) with the rear axle hub (outer rear twins).
Mesh axle = local Z, outer face at +Z (becomes local +Y in glTF).  Every part is 6-fold symmetric with sector
boundaries at PHASE + 60 k degrees, so the exporter can fold the six sectors onto one UV island set."""
import math, os, numpy as np
from lib import *
import bpy

PI = math.pi
R_TYRE, W_TYRE = 0.410, 0.235
N_SYM, PHASE = 6, -45.0         # sector k spans [PHASE + 60k, PHASE + 60(k+1)]
OFFSET = 0.1325                 # disc mounting face from the rim centre plane
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(HERE), 'tmp', 'tex')

FRONT_S, REAR_S = 1.15, 5.50
FRONT_X = 0.870
REAR_IN_X, REAR_OUT_X = 0.830 - 0.1325, 0.830 + 0.1325
PCD_R = 0.11113                 # 222.25 mm pitch circle
HOLE_R = 0.168


def tyre_profile():
    """(z, r) from the inner bead over the tread to the outer bead."""
    half = [(0.080, 0.2255), (0.092, 0.234), (0.103, 0.252), (0.1125, 0.282), (0.1175, 0.316), (0.1155, 0.348), (0.109, 0.372),
            (0.101, 0.389), (0.093, 0.400), (0.084, 0.4065)]
    tread = []
    for zg in (-0.050, -0.0165, 0.0165, 0.050):
        tread += [(zg - 0.0062, None), (zg - 0.0042, -0.012), (zg + 0.0042, -0.012), (zg + 0.0062, None)]
    pts = [(-z, r) for z, r in half]
    for z, d in tread:
        rr = R_TYRE - 0.0030 * (z / 0.084) ** 2
        pts.append((z, rr if d is None else rr + d))
    pts += [(z, r) for z, r in half[::-1]]
    return pts


def tyre_height_image():
    """Height map for one 60-degree sector of the tyre: u = sector angle, v = arclength across the section."""
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    os.makedirs(TEX, exist_ok=True)
    path = os.path.join(TEX, 'tyre_height.png')
    W, H = 1024, 512
    prof = np.array(tyre_profile())
    seg = np.linalg.norm(np.diff(prof, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)]); total = cum[-1]
    v_sh0 = cum[9] / total; v_sh1 = cum[len(prof) - 10] / total
    img = Image.new('L', (W, H), 128)
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 30)
    except Exception:
        font = ImageFont.load_default()
    for (v0, v1, flipv) in ((0.0, v_sh0, False), (v_sh1, 1.0, True)):
        y0 = int(v0 * H); y1 = int(v1 * H); hgt = y1 - y0
        for k in (0.10, 0.15, 0.86, 0.91):
            yy = y0 + int(k * hgt) if not flipv else y1 - int(k * hgt)
            d.line([(0, yy), (W, yy)], fill=166, width=2)
        yb = y0 + int(0.74 * hgt) if not flipv else y1 - int(0.74 * hgt)
        d.rectangle([0, yb - 3, W, yb + 3], fill=150)
        txt = Image.new('L', (W, 50), 0)
        dt = ImageDraw.Draw(txt)
        dt.text((60, 6), '225/80R17.5  123/122L', font=font, fill=255)
        dt.text((640, 6), 'TUBELESS  RADIAL', font=font, fill=255)
        if flipv:
            txt = txt.rotate(180)
        yy = y0 + int(0.40 * hgt) if not flipv else y1 - int(0.40 * hgt) - 50
        base = img.crop((0, yy, W, yy + 50))
        base = Image.composite(Image.new('L', (W, 50), 196), base, txt)
        img.paste(base, (0, yy))
    yt0 = int(v_sh0 * H); yt1 = int(v_sh1 * H); ht = yt1 - yt0
    n_blocks = 9
    for i in range(n_blocks):
        x = int((i + 0.5) * W / n_blocks)
        d.rectangle([x - 12, yt0 - 16, x + 12, yt0 + int(0.11 * ht)], fill=36)
        d.rectangle([x - 12 + W // (2 * n_blocks), yt1 - int(0.11 * ht), x + 12 + W // (2 * n_blocks), yt1 + 16], fill=36)
        for rib in range(5):
            yc = yt0 + int((0.12 + rib * 0.19) * ht)
            xo = x + (rib % 2) * (W // (2 * n_blocks))
            d.line([(xo - 22, yc - 10), (xo, yc + 7), (xo + 22, yc - 5), (xo + 36, yc + 10)], fill=66, width=4)
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    img.save(path)
    return path, cum / total


def tyre_mat():
    key = 'tyre_bump'
    if key in MATS:
        return MATS[key]
    path, _ = tyre_height_image()
    m = bpy.data.materials.new('src_tyre')
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.020, 0.020, 0.021, 1)
    b.inputs['Roughness'].default_value = 0.84
    img = bpy.data.images.load(path); img.colorspace_settings.name = 'Non-Color'
    tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img
    uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = 'decal'
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 1.0; bump.inputs['Distance'].default_value = 0.003
    nt.links.new(uv.outputs['UV'], tn.inputs['Vector'])
    nt.links.new(tn.outputs['Color'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    m['src_rgb'] = (0.02, 0.02, 0.021); m['src_metal'] = 0.0; m['src_rough'] = 0.84
    MATS[key] = m
    return m


def slathe(profile, segs, m, origin=(0, 0, 0)):
    """Lathe about local Z with the sector phase (segs must be a multiple of 6)."""
    assert segs % N_SYM == 0
    return lathe(profile, segs, 'z', origin, m=m, start=PHASE)


def tyre(segs=72):
    prof = tyre_profile()
    _, vfrac = tyre_height_image()
    g = lathe([(r, z) for z, r in prof], segs, 'z', m='tyre', arc=359.9999, start=PHASE)
    n = segs + 1
    duv = np.zeros((len(g.v), 2))
    for i in range(len(prof)):
        for j in range(n):
            duv[i * n + j] = (N_SYM * j / segs, 1.0 - vfrac[i])
    g.duv = duv
    g.m = [tyre_mat()] * len(g.f)
    g.flip()
    g.vn = None
    return g


def rim(segs=60):
    p = [(0.080, 0.2255), (0.086, 0.2320), (0.0895, 0.2318), (0.0890, 0.2235), (0.0790, 0.2160), (0.0640, 0.2120), (0.0300, 0.2060),
         (0.0050, 0.1950), (-0.0400, 0.2010), (-0.0640, 0.2120), (-0.0790, 0.2160), (-0.0890, 0.2235), (-0.0895, 0.2318), (-0.0860, 0.2320), (-0.0800, 0.2255)]
    return slathe([(r, z) for z, r in p], segs, 'wheel_silver')


def hexnut(m='zinc'):
    """Flanged wheel nut with stud end, base at z=0."""
    r = 0.0165; h = 0.024
    return lathe([(0.0, 0.0), (0.0235, 0.0), (0.0235, 0.004), (r * 1.155, 0.007), (r * 1.155, h - 0.003), (r * 1.0, h), (0.0105, h),
                  (0.0105, h + 0.012), (0.0085, h + 0.015), (0.0, h + 0.015)], 6, 'z', m=m, start=0.0)


def disc_sector(zprof, r0, r1, flip):
    """One 60-degree sector of the disc (starting at PHASE) with a hand hole in its first half."""
    def fn(th, r):
        th = np.asarray(th, dtype=np.float64); r = np.asarray(r, dtype=np.float64)
        th, r = np.broadcast_arrays(th, r)
        return np.stack([r * np.cos(th), r * np.sin(th), zprof(r)], axis=-1)
    t0 = math.radians(PHASE); t1 = t0 + 2 * PI / N_SYM
    outer = [(t0, r0), (t1, r0), (t1, r1), (t0, r1)]
    k = 16
    th_h = t0 + math.radians(15.0)
    hole = [(th_h + 0.150 * math.cos(2 * PI * i / k), HOLE_R + 0.020 * math.sin(2 * PI * i / k)) for i in range(k)]
    gu = np.linspace(t0, t1, 9)
    gv = np.linspace(r0, r1, 10)
    g = panel(fn, np.array(outer), [np.array(hole)], gu, gv, m='wheel_silver', flip=flip, flange=0.0, snap_u=list(gu), snap_v=list(gv))
    ring = np.array(hole)
    p = fn(ring[:, 0], ring[:, 1]); n = surf_normals(fn, ring[:, 0], ring[:, 1], flip=flip)
    q = p - n * 0.008
    f = [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)]
    lip = Geo(np.vstack([p, q]), f, ['wheel_silver'] * k)
    return join([g, lip])


def disc(zm, z_rim, flip):
    """Whole disc: plateau at zm for r < 0.138, S-shaped cone out to the rim well at r 0.200 (z_rim)."""
    def zprof(r):
        r = np.asarray(r, dtype=np.float64)
        t = np.clip((r - 0.138) / (0.200 - 0.138), 0, 1)
        sm = t * t * (3 - 2 * t)
        return zm + (z_rim - zm) * sm
    sec = disc_sector(zprof, 0.0805, 0.2005, flip)
    out = [sec.copy().rot('Z', 60.0 * i) for i in range(N_SYM)]
    return join(out), zprof


def nuts(zm):
    out = []
    for i in range(N_SYM):
        a = math.radians(PHASE + 45.0 + 60.0 * i)
        out.append(hexnut().move(PCD_R * math.cos(a), PCD_R * math.sin(a), zm))
    return join(out)


def front_wheel():
    zm = OFFSET
    parts = [tyre(), rim()]
    d, zprof = disc(zm, 0.012, flip=True)
    parts.append(nuts(zm))
    # hub with a domed cap (convex outwards)
    parts.append(slathe([(0.0805, zm - 0.004), (0.090, zm - 0.004), (0.090, zm + 0.010), (0.084, zm + 0.016), (0.080, zm + 0.040), (0.072, zm + 0.052),
                         (0.058, zm + 0.060), (0.036, zm + 0.066), (0.0, zm + 0.068)], 36, 'black_satin'))
    parts.append(slathe([(0.082, zm + 0.0165), (0.0835, zm + 0.020), (0.0815, zm + 0.024)], 36, 'chrome_dark'))
    # brake drum inside the rim (turns with the wheel)
    parts.append(slathe([(0.0, -0.105), (0.170, -0.105), (0.186, -0.095), (0.186, 0.050), (0.192, 0.058), (0.192, 0.072), (0.150, 0.078),
                         (0.142, zm - 0.010), (0.0805, zm - 0.010)], 36, 'steel_dark'))
    return d, join(parts)


def rear_wheel():
    zm = -OFFSET
    parts = [tyre(), rim()]
    d, zprof = disc(zm, -0.012, flip=True)
    parts.append(nuts(zm))
    # rear axle hub protruding through the deep dish, with the axle-shaft flange and its six bolts
    parts.append(slathe([(0.0805, zm - 0.002), (0.094, zm - 0.002), (0.094, zm + 0.012), (0.086, zm + 0.020), (0.080, zm + 0.080), (0.090, zm + 0.088),
                         (0.090, zm + 0.100), (0.050, zm + 0.100), (0.046, zm + 0.112), (0.030, zm + 0.116), (0.0, zm + 0.116)], 36, 'black_satin'))
    for i in range(N_SYM):
        a = math.radians(PHASE + 15.0 + 60.0 * i)
        parts.append(lathe([(0.0, 0.0), (0.0095, 0.0), (0.0095, 0.009), (0.0, 0.009)], 6, 'z', (0.068 * math.cos(a), 0.068 * math.sin(a), zm + 0.100), m='steel_dark'))
    parts.append(slathe([(0.0, zm - 0.008), (0.150, zm - 0.008), (0.170, zm - 0.03), (0.186, -0.04), (0.186, -0.120)], 36, 'steel_dark'))
    return d, join(parts)


def build():
    fd, fo = front_wheel()
    rd, ro = rear_wheel()
    objs = []
    for g, nm, grp, kw in ((fd, 'WheelF_disc', 'WheelF', dict(recalc=False)), (fo, 'WheelF_rest', 'WheelF', dict(sharp=38)),
                           (rd, 'WheelR_disc', 'WheelR', dict(recalc=False)), (ro, 'WheelR_rest', 'WheelR', dict(sharp=38))):
        o = emit(g, nm, grp, td=1.0, **kw)
        o['sym_n'] = N_SYM; o['sym_phase'] = PHASE
        objs.append(o)
    f_disc, f_rest, r_disc, r_rest = objs
    ML = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    MR = Matrix(((0, 0, -1, 0), (1, 0, 0, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    places = [('Wheel_FL', FRONT_X, FRONT_S, 'F'), ('Wheel_FR', -FRONT_X, FRONT_S, 'F'),
              ('Wheel_RL_inner', REAR_IN_X, REAR_S, 'F'), ('Wheel_RL_outer', REAR_OUT_X, REAR_S, 'R'),
              ('Wheel_RR_inner', -REAR_IN_X, REAR_S, 'F'), ('Wheel_RR_outer', -REAR_OUT_X, REAR_S, 'R')]
    for name, x, s, kind in places:
        M = Matrix.Translation((x, Y(s), R_TYRE)) @ (ML if x > 0 else MR)
        for src in ((f_disc, f_rest) if kind == 'F' else (r_disc, r_rest)):
            o = dup(src, M, name + '__' + src.name)
            o['grp'] = 'Wheel'
            o['wheel'] = name
            o['wheel_mesh'] = 'Front' if kind == 'F' else 'Rear'
    for o in objs:
        o.hide_render = True
        o['proto'] = True
