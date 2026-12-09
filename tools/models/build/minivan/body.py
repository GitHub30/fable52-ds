"""Body skin: painted panels with real gaps, glazing with frit, pillar garnishes, lamp covers."""
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
import surf, layout as L
from surf import SIDE_R, SIDE_L, TOP, FRONT, REAR, OBL_R, FRONT_UP, XF, XR, ARCH_R, WHEEL_R
from skin import Part, skin_part, offset_part, biggest, GAP, PANEL_FLANGE, OPEN_FLANGE, mesh_region, flange, merge_parts
from layout import mirror_s, mirror_y, xf

G2 = GAP / 2


def depth_mult(P):
    r1 = np.hypot(P[:, 0] - XF, P[:, 2] - WHEEL_R); r2 = np.hypot(P[:, 0] - XR, P[:, 2] - WHEEL_R)
    arch = (np.abs(r1 - ARCH_R) < 0.02) | (np.abs(r2 - ARCH_R) < 0.02)
    low = P[:, 2] < 0.24
    return np.where(arch, 3.2, np.where(low, 2.6, 1.0))


def panel_spec(gap=GAP, depth=0.010):
    return [(0.0011, 0.0011, 45, False), (0.0017, -depth, 90, False), (0.0017, -depth, 0, True), (gap * 0.5 + 0.0004, -depth, 0, False)]


class Skin:
    def __init__(self):
        self.parts = []
        self.regions = {}        # name -> (chart, polygon) for debugging and for add-on placement
        self.S = L.side_layout(); self.Tp = L.top_layout(); self.Fr = L.front_layout()
        self.Re = L.rear_layout(self.S); self.FB = L.front_bumper_layout(self.Fr)
        self.NB = L.nose_band_layout(self.Fr, self.Tp); self.OB = L.obl_layout(self.S, self.Tp)

    def add(self, p, mirror=False):
        self.parts.append(p)
        if mirror:
            self.parts.append(p.mirrored())

    def panel(self, chart, poly, name, mirror=False, h=0.11, gap=G2, **kw):
        poly = biggest(poly.buffer(-gap, join_style='round'))
        self.regions[name] = (chart, poly)
        p = skin_part(chart, poly, 'paint', 'Body', name, panel_spec(), depth_mult, h=h, **kw)
        self.add(p, mirror)
        return p

    def glass(self, chart, poly, name, mat='glass_window', mirror=False, frit=0.028, inset=0.002, h=0.10, frit_fn=None):
        poly = biggest(poly.buffer(-inset, join_style='round'))
        self.regions[name] = (chart, poly)
        p = skin_part(chart, poly, mat, 'Glass', name, None, h=h)
        self.add(p, mirror)
        if frit:
            inner = poly.buffer(-frit, join_style='round') if frit_fn is None else frit_fn(poly)
            ring = poly.difference(inner)
            if not ring.is_empty:
                for g in (ring.geoms if hasattr(ring, 'geoms') else [ring]):
                    if g.area < 1e-5: continue
                    f = skin_part(chart, g, 'frit', 'Details', name + '_frit', None, h=h)
                    self.add(offset_part(f, 0.0035), mirror)
        return p

    def trim(self, chart, poly, name, mat='black_gloss', mirror=False, inset=0.0012, back=True, h=0.10, node='Details', lift=0.0):
        poly = biggest(poly.buffer(-inset, join_style='round'))
        self.regions[name] = (chart, poly)
        p = skin_part(chart, poly, mat, node, name, [(0.0008, 0.0008, 45, False), (0.0012, 0.005, 90, False)], h=h)
        if lift:
            p.V = p.V + p.N * lift
        self.add(p, mirror)
        if back:
            b = skin_part(chart, biggest(poly.buffer(0.012)), 'frit', 'Details', name + '_back', None, h=h)
            self.add(offset_part(b, 0.0055), mirror)
        return p

    # ------------------------------------------------------------------ build
    def build(self):
        S, Tp, Fr, Re, FB, NB, OB = self.S, self.Tp, self.Fr, self.Re, self.FB, self.NB, self.OB
        # ---------------- side (right, mirrored)
        self.panel(SIDE_R, S['front_door'], 'front_door', True)
        self.panel(SIDE_R, S['slide_door'], 'slide_door', True)
        self.glass(SIDE_R, S['fq_glass'], 'fq_glass', mirror=True, frit=0.016)
        self.glass(SIDE_R, S['fd_glass'], 'fd_glass', mirror=True, frit=0.012)
        self.glass(SIDE_R, S['sd_glass'], 'sd_glass', mirror=True, frit=0.022)
        for k in ('divider', 'b_pillar_f', 'b_pillar_r', 'c_pillar_f', 'c_pillar_r'):
            self.trim(SIDE_R, S[k], k, mirror=True)
        # ---------------- oblique: fender, roof rail, sliding door frame
        self.panel(OBL_R, OB['fender_R'], 'fender', True, h=0.09)
        self.panel(OBL_R, OB['rail_R'], 'rail', True, h=0.08)
        self.panel(OBL_R, OB['sd_frame_R'], 'sd_frame', True, h=0.08)
        # ---------------- top
        self.panel(TOP, Tp['bonnet'], 'bonnet', h=0.11)
        roof = Tp['roof'].difference(Tp['moonroof_R'].buffer(0.004)).difference(Tp['moonroof_L'].buffer(0.004))
        self.panel(TOP, roof, 'roof', h=0.14)
        self.glass(TOP, Tp['windscreen'], 'windscreen', mat='glass_clear', frit=0.045, h=0.11,
                   frit_fn=lambda p: biggest(p.buffer(-0.030).intersection(box(0, -2, 1.705, 2)).union(p.buffer(-0.030).intersection(box(1.70, -2, 3, 2)).buffer(-0.02))))
        self.glass(TOP, Tp['moonroof_R'], 'moonroof', frit=0.035, mirror=True)
        self.trim(TOP, Tp['cowl'], 'cowl', mat='black_plastic', back=False, inset=0.002)
        # ---------------- front
        self.panel(FRONT, FB['front_bumper'], 'front_bumper', h=0.10)
        self.panel(FRONT_UP, NB['nose_band'], 'nose_band', h=0.08)
        self.glass(FRONT, Fr['lamp_up_R'], 'lamp_up', mat='glass_clear', frit=0, mirror=True, inset=0.0025, h=0.06)
        self.glass(FRONT, Fr['lamp_low_R'], 'lamp_low', mat='glass_clear', frit=0, mirror=True, inset=0.0025, h=0.06)
        # ---------------- rear
        self.panel(REAR, Re['tailgate'], 'tailgate', h=0.11)
        self.panel(REAR, Re['rear_bumper'].difference(Re['reflector_R'].buffer(0.003)).difference(mirror_s(Re['reflector_R']).buffer(0.003)),
                   'rear_bumper', h=0.10)
        self.panel(REAR, Re['quarter_R'], 'quarter_R', h=0.10)
        ql = mirror_s(Re['quarter_R'])
        ffl = mirror_s(Re['fuel_flap'])
        self.panel(REAR, biggest(ql.difference(ffl)), 'quarter_L', h=0.10)
        self.panel(REAR, ffl, 'fuel_flap', h=0.06, gap=0.0018)
        self.glass(REAR, Re['rear_glass'], 'rear_glass', frit=0.040, h=0.10)
        self.glass(REAR, Re['rq_glass_R'], 'rq_glass_R', frit=0.026, h=0.09)
        self.glass(REAR, mirror_s(Re['rq_glass_R']), 'rq_glass_L', frit=0.026, h=0.09)
        # the roof rail wins over the black D pillar / header trims where they meet
        rail_r = xf(biggest(OB['rail_R'].intersection(box(4.05, -5, 6, 5))), OBL_R, REAR).buffer(0.0025)
        rail_l = mirror_s(rail_r)
        dpr = biggest(Re['d_pillar_R'].difference(rail_r))
        roof_r = xf(biggest(self.regions['roof'][1].intersection(box(4.2, -2, 6, 2))), TOP, REAR).buffer(0.003)
        band = biggest(Re['rear_top_band'].intersection(box(-0.505, 0, 0.505, 3)).difference(rail_r).difference(rail_l).difference(roof_r))
        self.trim(REAR, dpr, 'd_pillar_R')
        self.trim(REAR, mirror_s(dpr), 'd_pillar_L')
        self.trim(REAR, band, 'rear_top_band')
        self.trim(REAR, Re['rear_bot_band'], 'rear_bot_band')
        # roof rear header: everything between the roof panel, the rails and the rear screen band that is still open
        RU = surf.REAR_UP
        cap = xf(box(4.42, -0.74, 4.74, 0.74), TOP, RU)
        cover = []
        for nm, bx in (('roof', box(4.2, -2, 6, 2)), ('rail', box(4.05, -5, 6, 5)), ('d_pillar_R', None), ('d_pillar_L', None), ('rear_top_band', None),
                       ('rear_glass', None), ('rq_glass_R', None), ('rq_glass_L', None)):
            ch, pg = self.regions[nm]
            if bx is not None:
                pg = biggest(pg.intersection(bx))
            g = xf(pg, ch, RU)
            cover.append(g.buffer(GAP if ch is not REAR else 0.003))
            if nm == 'rail':
                cover.append(mirror_s(cover[-1]))
        cap = cap.difference(unary_union(cover)).buffer(-0.004).buffer(0.004)
        for g in (cap.geoms if hasattr(cap, 'geoms') else [cap]):
            if g.area > 2e-4:
                self.panel(RU, g, 'roof_rear', h=0.07, gap=0.0)
        gar = Re['garnish']
        for k in ('lamp_wing_R',):
            gar = gar.difference(Re[k].buffer(0.0015)).difference(mirror_s(Re[k]).buffer(0.0015))
        self.trim(REAR, biggest(gar), 'garnish', h=0.08)
        return self.parts
