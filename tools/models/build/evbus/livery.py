"""Livery of the EV bus, painted procedurally (PIL + numpy) as one strip unrolled round the body.

Image x = t / TT (t = perimeter parameter mod 2 UTOT: 0 = front centre, along the left side, rear centre at UTOT,
back along the right side), image y = height z (top row = ZI, the end of the roof-edge radius).
All graphics are original: black upper body, silver skirt / roof edge / corner frames, green and blue-violet
diagonal sweeps, white lower band with abstract blob shapes, "Electric Bus" lettering and generic pictograms.
No operator, expo or manufacturer marks."""
import math, os, numpy as np
from lib import *
from shell import *

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(HERE), 'tmp', 'tex')
ZI = ZSH + RR * PI / 2
PXM = 360.0                       # pixels per metre (source image; the bake resamples into the atlas)
SS = 2                            # supersampling for antialiased masks
FONT_LAT = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'

C = {
    'black': (10, 10, 12), 'white': (236, 238, 240), 'skirt': (176, 180, 186), 'silver': (196, 200, 206),
    'violet': (92, 58, 204), 'blue': (36, 86, 222), 'green': (104, 196, 38), 'green2': (176, 220, 40),
    'red': (214, 28, 40), 'bblue': (28, 96, 212), 'grey': (196, 200, 208), 'line': (40, 42, 46),
    'sign_blue': (18, 70, 170),
}


class Canvas:
    def __init__(self):
        self.W = int(round(TT * PXM)); self.H = int(round(ZI * PXM))
        self.rgb = np.zeros((self.H, self.W, 3), np.float32)
        self.rgb[:] = np.array(C['black'], np.float32) / 255.0
        self.metal = np.zeros((self.H, self.W), np.float32)
        self.rough = np.full((self.H, self.W), 0.25, np.float32)

    def px(self, t, z):
        return (np.asarray(t) / TT * self.W, (ZI - np.asarray(z)) / ZI * self.H)

    def mask_poly(self, pts_tz, wrap=True):
        """Antialiased mask of a polygon given in (t, z)."""
        from PIL import Image, ImageDraw
        m = Image.new('L', (self.W * SS, self.H * SS), 0)
        d = ImageDraw.Draw(m)
        p = np.asarray(pts_tz, dtype=np.float64)
        shifts = [0.0]
        if wrap:
            if p[:, 0].min() < 0:
                shifts.append(TT)
            if p[:, 0].max() > TT:
                shifts.append(-TT)
        for sh in shifts:
            x, y = self.px(p[:, 0] + sh, p[:, 1])
            d.polygon([(float(a) * SS, float(b) * SS) for a, b in zip(x, y)], fill=255)
        m = m.resize((self.W, self.H), Image.BOX)
        return np.asarray(m, np.float32) / 255.0

    def rect(self, t0, t1, z0, z1):
        return self.mask_poly([(t0, z0), (t1, z0), (t1, z1), (t0, z1)])

    def fill(self, mask, col, metal=None, rough=None):
        c = np.array(col, np.float32) / 255.0 if np.ndim(col) == 1 else col
        a = mask[..., None]
        self.rgb = self.rgb * (1 - a) + c * a
        if metal is not None:
            self.metal = self.metal * (1 - mask) + metal * mask
        if rough is not None:
            self.rough = self.rough * (1 - mask) + rough * mask

    def grad(self, t0, t1, c0, c1):
        """Horizontal colour ramp image between t0 and t1."""
        x = (np.arange(self.W) + 0.5) / self.W * TT
        k = np.clip((x - t0) / (t1 - t0), 0, 1)[None, :, None]
        a = np.array(c0, np.float32) / 255.0; b = np.array(c1, np.float32) / 255.0
        return np.broadcast_to(a * (1 - k) + b * k, (self.H, self.W, 3))


def side_poly(pts_sz, side):
    p = np.asarray(pts_sz, dtype=np.float64)
    t = tL(p[:, 0]) if side > 0 else tR(p[:, 0])
    return np.column_stack([t, p[:, 1]])


def blob_layer(cv, rng, side, s0, s1, z0, z1, n_groups, rmin, rmax, exclude=()):
    """Metaball blobs (union of soft balls thresholded) inside the band, returned as a mask over the canvas."""
    t0 = float(min(tL(s0) if side > 0 else tR(s0), tL(s1) if side > 0 else tR(s1)))
    t1 = float(max(tL(s0) if side > 0 else tR(s0), tL(s1) if side > 0 else tR(s1)))
    x0, y0 = cv.px(t0, z1); x1, y1 = cv.px(t1, z0)
    x0 = int(max(0, x0 - 2)); x1 = int(min(cv.W, x1 + 2)); y0 = int(max(0, y0 - 2)); y1 = int(min(cv.H, y1 + 2))
    xs = (np.arange(x0, x1) + 0.5) / cv.W * TT
    zs = ZI - (np.arange(y0, y1) + 0.5) / cv.H * ZI
    TX, ZZ = np.meshgrid(xs, zs)
    f = np.zeros_like(TX)
    for _ in range(n_groups):
        ct = rng.uniform(t0, t1); cz = rng.uniform(z0 - 0.1, z1 + 0.1)
        k = rng.integers(1, 5)
        ang = rng.uniform(0, 2 * PI)
        for j in range(k):
            r = rng.uniform(rmin, rmax) * (0.75 ** j)
            f += r * r / ((TX - ct) ** 2 + (ZZ - cz) ** 2 + 1e-6)
            ang += rng.normal(0, 0.9)
            step = r * rng.uniform(0.9, 1.6)
            ct += math.cos(ang) * step; cz += math.sin(ang) * step * 0.7
    # smooth threshold (about 1.5 px wide edge)
    m = np.clip(np.log(np.maximum(f, 1e-9)) * 28.0 + 0.5, 0, 1).astype(np.float32)
    out = np.zeros((cv.H, cv.W), np.float32)
    out[y0:y1, x0:x1] = m
    return out


def text_mask(cv, text, t_left, z_base, cap_h, font=FONT_LAT, anchor='left'):
    from PIL import Image, ImageDraw, ImageFont
    size_px = int(cap_h / 0.72 * PXM * SS)
    f = ImageFont.truetype(font, size_px)
    m = Image.new('L', (cv.W * SS, cv.H * SS), 0)
    d = ImageDraw.Draw(m)
    x, y = cv.px(t_left, z_base)
    w = d.textlength(text, font=f)
    xx = x * SS - (w if anchor == 'right' else (w / 2 if anchor == 'centre' else 0))
    d.text((xx, y * SS), text, font=f, fill=255, anchor='ls')
    m = m.resize((cv.W, cv.H), Image.BOX)
    return np.asarray(m, np.float32) / 255.0


def pictogram_mask(cv, kind, t_c, z_c, size):
    """White symbol mask (wheelchair or stroller) inside a square of `size` metres centred at (t_c, z_c)."""
    from PIL import Image, ImageDraw
    N = 256
    im = Image.new('L', (N, N), 0)
    d = ImageDraw.Draw(im)
    if kind == 'wheelchair':
        d.ellipse([112, 30, 144, 62], fill=255)                           # head
        d.line([(124, 74), (118, 150), (172, 150), (196, 210)], fill=255, width=20, joint='curve')
        d.line([(118, 100), (170, 100)], fill=255, width=16)
        d.arc([52, 112, 172, 232], 110, 400, fill=255, width=16)          # wheel
    else:   # stroller with an adult
        d.ellipse([62, 26, 92, 56], fill=255)
        d.line([(76, 64), (70, 140), (60, 220)], fill=255, width=18)
        d.line([(72, 100), (118, 120)], fill=255, width=14)
        d.pieslice([108, 64, 220, 176], 180, 360, fill=255)               # hood
        d.rectangle([116, 118, 214, 170], fill=255)
        d.line([(116, 120), (104, 100)], fill=255, width=10)
        for cx in (132, 196):
            d.ellipse([cx - 16, 186, cx + 16, 218], fill=255)
    from PIL import Image as I
    x0, y0 = cv.px(t_c - size / 2, z_c + size / 2)
    pw = int(round(size / TT * cv.W * 0.78)); ph = pw
    sm = im.resize((max(pw, 4), max(ph, 4)), I.LANCZOS)
    out = np.zeros((cv.H, cv.W), np.float32)
    ox = int(round(x0 + size / TT * cv.W * 0.11)); oy = int(round(y0 + size / ZI * cv.H * 0.11))
    a = np.asarray(sm, np.float32) / 255.0
    out[oy:oy + a.shape[0], ox:ox + a.shape[1]] = a
    return out


def paint():
    os.makedirs(TEX, exist_ok=True)
    p_base = os.path.join(TEX, 'livery_base.png'); p_mr = os.path.join(TEX, 'livery_mr.png')
    if os.path.exists(p_base) and os.path.exists(p_mr):
        return p_base, p_mr
    from PIL import Image
    cv = Canvas()
    rng = np.random.default_rng(2025)
    tl0, tl1 = float(tL(S_SF - 0.02)), float(tL(S_SR + 0.02))
    # ---------------------------------------------------------------- sides: skirt, white band, lines
    for side in (1, -1):
        a, b = (tl0, tl1) if side > 0 else (TT - tl1, TT - tl0)
        cv.fill(cv.rect(a, b, ZB - 0.05, Z_BAND0), C['skirt'], metal=0.55, rough=0.30)
        cv.fill(cv.rect(a, b, Z_BAND0, Z_BAND1), C['white'], metal=0.0, rough=0.25)
    # blobs (three colour layers, then small dots)
    for side in (1, -1):
        s0, s1 = 2.42, 6.66
        band = cv.rect(*(sorted([float(tL(s0)), float(tL(s1))]) if side > 0 else sorted([float(tR(s0)), float(tR(s1))])), Z_BAND0 + 0.012, Z_BAND1)
        cols = ['grey'] * 10 + ['bblue'] * 17 + ['red'] * 15
        rng.shuffle(cols)
        # first a few large pale shapes, then the coloured ones; every group is thresholded on its own
        for col in ['grey'] * 6 + cols:
            big = col == 'grey'
            m = blob_layer(cv, rng, side, s0, s1, Z_BAND0, Z_BAND1, 1, 0.10 if big else 0.07, 0.19 if big else 0.15)
            cv.fill(m * band, C[col])
        for _ in range(26):
            s = rng.uniform(s0 + 0.1, s1 - 0.1); z = rng.uniform(Z_BAND0 + 0.06, Z_BAND1 - 0.06); r = rng.uniform(0.018, 0.045)
            t = float(tL(s) if side > 0 else tR(s))
            ang = np.linspace(0, 2 * PI, 24, endpoint=False)
            cv.fill(cv.mask_poly(np.column_stack([t + r * np.cos(ang), z + r * np.sin(ang)])), C[('red', 'bblue', 'grey')[rng.integers(0, 3)]])
    # thin dark line between skirt and band, and arch outlines
    for side in (1, -1):
        a, b = (tl0, tl1) if side > 0 else (TT - tl1, TT - tl0)
        cv.fill(cv.rect(a, b, Z_BAND0 - 0.006, Z_BAND0 + 0.006), C['line'])
        for sc in (S_FA, S_RA):
            ang = np.linspace(PI * 0.97, PI * 0.03, 40)
            r0, r1 = ARCH_R + 0.115, ARCH_R + 0.13
            outer = [(sc + r1 * math.cos(x), ARCH_ZC + r1 * math.sin(x)) for x in ang]
            inner = [(sc + r0 * math.cos(x), ARCH_ZC + r0 * math.sin(x)) for x in ang[::-1]]
            cv.fill(cv.mask_poly(side_poly(outer + inner, side)), C['line'])
    # ---------------------------------------------------------------- upper graphics (stations, same on both sides)
    for side in (1, -1):
        # top stripe: blue-violet at the front, green towards the rear
        a = side_poly([(S_SF + 0.02, 2.612), (3.66, 2.612), (3.66, ZSH + 0.01), (S_SF + 0.02, ZSH + 0.01)], side)
        g = cv.grad(float(tL(0.6) if side > 0 else tR(0.6)), float(tL(3.6) if side > 0 else tR(3.6)), C['violet'], C['blue'])
        m = cv.mask_poly(a)
        cv.rgb = cv.rgb * (1 - m[..., None]) + g * m[..., None]
        a = side_poly([(3.66, 2.612), (S_SR - 0.02, 2.612), (S_SR - 0.02, ZSH + 0.01), (3.66, ZSH + 0.01)], side)
        cv.fill(cv.mask_poly(a), C['green'])
        # big diagonal sweep in the pier between the front door / second window and the rear door
        s_a, s_b = (2.42, 3.70)
        viol = side_poly([(s_a, Z_BAND1), (3.02, Z_BAND1), (s_b, 2.24), (s_b, 2.612), (3.30, 2.612), (s_a, 1.70)], side)
        m = cv.mask_poly(viol)
        g = cv.grad(float(tL(s_a) if side > 0 else tR(s_a)), float(tL(s_b) if side > 0 else tR(s_b)), C['violet'], C['blue'])
        cv.rgb = cv.rgb * (1 - m[..., None]) + g * m[..., None]
        grn = side_poly([(3.02, Z_BAND1), (3.36, Z_BAND1), (s_b, 1.74), (s_b, 2.24)], side)
        m = cv.mask_poly(grn)
        g = cv.grad(float(tL(3.0) if side > 0 else tR(3.0)), float(tL(3.7) if side > 0 else tR(3.7)), C['green'], C['green2'])
        cv.rgb = cv.rgb * (1 - m[..., None]) + g * m[..., None]
        # a thinner green sweep rising behind the rear door / emergency door
        grn2 = side_poly([(4.86, Z_BAND1), (5.02, Z_BAND1), (5.70, 2.612), (5.54, 2.612)], side)
        cv.fill(cv.mask_poly(grn2), C['green'])
        # lettering on the rear-most side panel (below the small rear window)
        if side > 0:
            cv.fill(text_mask(cv, 'Electric Bus', float(tL(6.50)), 1.47, 0.095, anchor='right'), C['white'])
        else:
            cv.fill(text_mask(cv, 'Electric Bus', float(tR(6.50)), 1.47, 0.095, anchor='left'), C['white'])
    # ---------------------------------------------------------------- front and rear corner frames (silver)
    for sg in (1, -1):
        a = np.array([UF + 0.285, UF + 0.385]) * sg
        cv.fill(cv.rect(a.min(), a.max(), Z_BAND0, ZSH + 0.01), C['silver'], metal=0.55, rough=0.28)
        # rear corner C-frame
        t0, t1 = US1 - 0.04, US1 + UC + 0.10
        if sg < 0:
            t0, t1 = TT - t1, TT - t0
        cv.fill(cv.rect(t0, t1, ZB - 0.05, ZSH + 0.01), C['silver'], metal=0.55, rough=0.28)
    # green line inside the right rear frame (continuation of the right side's sweep)
    tc = TT - (US1 + UC + 0.05)
    zz = np.linspace(0.30, ZSH, 30)
    tt = tc + 0.05 * np.sin((zz - 0.3) / (ZSH - 0.3) * PI)
    cv.fill(cv.mask_poly(np.vstack([np.column_stack([tt - 0.03, zz]), np.column_stack([tt[::-1] + 0.03, zz[::-1]])])), C['green'])
    # ---------------------------------------------------------------- roof edge band: silver along the sides
    cv.fill(cv.rect(tl0 - 0.2, tl1 + 0.2, ZSH, ZI + 0.05), C['silver'], metal=0.55, rough=0.28)
    cv.fill(cv.rect(TT - tl1 - 0.2, TT - tl0 + 0.2, ZSH, ZI + 0.05), C['silver'], metal=0.55, rough=0.28)
    # front cap: silver centre with blue-violet accent bands
    for tshift in (0.0, TT):
        cap = [(-0.66 + tshift, ZI + 0.05), (0.66 + tshift, ZI + 0.05), (0.76 + tshift, 2.66), (-0.76 + tshift, 2.66)]
        cv.fill(cv.mask_poly(cap, wrap=False), C['silver'], metal=0.55, rough=0.28)
        for sg in (1, -1):
            band = [(sg * 0.60 + tshift, ZI + 0.05), (sg * 0.74 + tshift, ZI + 0.05), (sg * 0.92 + tshift, 2.40), (sg * 0.80 + tshift, 2.40)]
            cv.fill(cv.mask_poly(band, wrap=False), C['violet'], metal=0.0, rough=0.25)
    # rear cap: silver centre
    cap = [(UTOT - 0.70, ZI + 0.05), (UTOT + 0.70, ZI + 0.05), (UTOT + 0.80, 2.64), (UTOT - 0.80, 2.64)]
    cv.fill(cv.mask_poly(cap), C['silver'], metal=0.55, rough=0.28)
    # ---------------------------------------------------------------- pictograms
    def picto(t, z, size, kind):
        cv.fill(cv.rect(t - size / 2, t + size / 2, z - size / 2, z + size / 2), C['sign_blue'])
        cv.fill(pictogram_mask(cv, kind, t, z, size), C['white'])
    picto(-0.985, 2.55, 0.12, 'stroller'); picto(TT - 0.985 + 0.0, 2.55, 0.12, 'stroller')
    picto(0.985, 2.55, 0.12, 'wheelchair')
    # left side: on the front door's lower panel and beside the entrance door
    picto(float(tL(FD_S0 + 0.22)), 1.00, 0.10, 'wheelchair'); picto(float(tL(FD_S0 + 0.34)), 1.00, 0.10, 'stroller')
    picto(float(tL(MD_S0 - 0.12)), 1.62, 0.09, 'wheelchair')
    # emergency door outline marking (right side): thin white frame line on the panel
    img = Image.fromarray((np.clip(cv.rgb, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGB')
    img.save(p_base)
    mr = np.stack([np.zeros_like(cv.rough), cv.rough, cv.metal], axis=-1)
    Image.fromarray((np.clip(mr, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGB').save(p_mr)
    return p_base, p_mr


def livery_mat():
    key = 'livery'
    if key in MATS:
        return MATS[key]
    p_base, p_mr = paint()
    m = bpy.data.materials.new('src_livery')
    m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links
    b = N['Principled BSDF']
    uv = N.new('ShaderNodeUVMap'); uv.uv_map = 'decal'
    mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0 / TT, 1.0 / ZI, 1.0)
    Lk.new(uv.outputs['UV'], mp.inputs['Vector'])
    tb = N.new('ShaderNodeTexImage'); tb.image = bpy.data.images.load(p_base); tb.extension = 'REPEAT'; tb.interpolation = 'Cubic'
    Lk.new(mp.outputs['Vector'], tb.inputs['Vector']); Lk.new(tb.outputs['Color'], b.inputs['Base Color'])
    im = bpy.data.images.load(p_mr); im.colorspace_settings.name = 'Non-Color'
    tm = N.new('ShaderNodeTexImage'); tm.image = im; tm.extension = 'REPEAT'
    Lk.new(mp.outputs['Vector'], tm.inputs['Vector'])
    sp = N.new('ShaderNodeSeparateColor')
    Lk.new(tm.outputs['Color'], sp.inputs[0])
    Lk.new(sp.outputs[1], b.inputs['Roughness']); Lk.new(sp.outputs[2], b.inputs['Metallic'])
    b.inputs['Coat Weight'].default_value = 0.5; b.inputs['Coat Roughness'].default_value = 0.05
    m['src_metal'] = 0.0; m['src_rough'] = 0.25
    MATS[key] = m
    return m


import bpy  # noqa: E402  (used by livery_mat)
