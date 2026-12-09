"""Exterior add-on parts: mouldings, grille, lamp units, mirrors, handles, wipers, spoiler, plates,
wheel-arch liners, underbody, exhaust."""
import numpy as np
import shapely
from shapely.geometry import Polygon, box, LineString
from shapely import affinity
import surf, layout as LY
from surf import SIDE_R, SIDE_L, TOP, FRONT, REAR, FO_, RO_, OBL_R, FRONT_UP, XF, XR, ARCH_R, WHEEL_R, sstep
from skin import Part, merge_parts, dense, smooth_poly, biggest, round_corners, skin_part, offset_part, mesh_region
from prims import (mk, xform, rot, grid, lathe, sweep, prism, rbox, disc, skin_sweep, skin_curve, half_round, rounded_rect, ring_sweep,
                   ellipse, tri_poly, unit, frame_from, auto_normals)
from layout import mirror_s, mirror_y, belt_f, belt_r, dlo_top, BELT_CH, TOP_CH


def on_skin(part, chart, flip=None):
    """vertices given as (u, v, w): chart coordinates + offset along the skin normal -> model space.
    The triangle winding is reversed automatically when the chart frame (u, v, n) is left-handed."""
    P = chart.to3d(part.V[:, :2]); N = surf.normal(P)
    V = P + N * part.V[:, 2:3]
    if flip is None:
        c = part.V[:, :2].mean(0); e = 0.01
        p0, pu, pv = chart.to3d(np.array([c, c + [e, 0], c + [0, e]]))
        flip = bool(np.cross(pu - p0, pv - p0) @ surf.normal(p0[None])[0] < 0)
    T = part.T[:, ::-1] if flip else part.T
    return mk(V, T, part.mat, part.node, part.name)


def chart_handed(chart):
    """True when (u, v, outward normal) is a left-handed frame for the chart (triangles must be flipped)"""
    p0 = chart.to3d(np.array([[0.3, 1.0]])) if chart.name in ('front', 'rear') else chart.to3d(np.array([[2.0, 0.9]]))
    return False


def flat_strip(w, lift=0.0):
    return np.array([(-w / 2, lift), (w / 2, lift)])


class Exterior:
    def __init__(self, sk):
        self.sk = sk
        self.parts = []
        self.lens = []          # (material, name, centre) of every lamp lens piece

    def add(self, p, mirror=False):
        if isinstance(p, (list, tuple)):
            for q in p: self.add(q, mirror)
            return
        self.parts.append(p)
        if mirror:
            self.parts.append(p.mirrored())

    def lens_piece(self, p, mirror=False):
        self.add(p, mirror)
        self.lens.append((p.mat, p.name, p.V.mean(0)))
        if mirror:
            c = p.V.mean(0).copy(); c[1] *= -1
            self.lens.append((p.mat, p.name + '_L', c))

    # ------------------------------------------------------------------ mouldings
    def mouldings(self):
        xs = np.linspace(0.975, 2.398, 40)
        self.add(skin_sweep(SIDE_R, np.stack([xs, belt_f(xs) - 0.011], -1), half_round(0.019, 0.0045, 4), 'chrome', name='belt_f',
                            offset=0.0005, h=0.05), True)
        xs = np.linspace(0.985, 4.575, 150)
        self.add(skin_sweep(SIDE_R, np.stack([xs, dlo_top(xs) + 0.005], -1), half_round(0.016, 0.0045, 4), 'chrome', name='dlo_top',
                            offset=0.0005, h=0.045), True)
        xs = np.linspace(2.62, 4.56, 70)
        self.add(skin_sweep(SIDE_R, np.stack([xs, belt_r(xs) - 0.005], -1), half_round(0.0095, 0.0035, 3), 'chrome', name='belt_r',
                            offset=0.0005, h=0.06), True)
        # roof ditch mouldings
        yd = self.sk.Tp['_yd']
        xs = np.linspace(1.935, 4.64, 80)
        self.add(skin_sweep(TOP, np.stack([xs, yd(xs) + 0.008], -1), np.array([(-0.0085, 0.0005), (-0.006, -0.0035), (0.006, -0.0035), (0.0085, 0.0005)]),
                            'rubber', name='ditch', closed_profile=False, caps=False, flip=True, h=0.08), True)
        # B pillar kink blade (chrome)
        wedge = smooth_poly([(2.381, 1.236, 'c'), (2.394, 1.366, 'c'), (2.50, 1.352), (2.60, 1.318), (2.695, 1.273, 'c'), (2.58, 1.262), (2.50, 1.250)],
                            closed=True, n=6)
        wp = round_corners(biggest(Polygon(wedge).buffer(0)), 0.003, 0.0)
        p = skin_part(SIDE_R, wp, 'chrome', 'Details', 'kink', [(0.0015, 0.0015, 45, False), (0.0025, 0.0075, 90, False)], h=0.05)
        p.V = p.V + p.N * 0.0055
        self.add(p, True)
        # windscreen side seals / A pillar black strip
        ws_side = self.sk.Tp['_ws_side']
        xs = np.linspace(0.90, 1.87, 40)
        self.add(skin_sweep(TOP, np.stack([xs, ws_side(xs) + 0.001], -1), np.array([(-0.004, 0.001), (0.0, 0.003), (0.004, 0.001)]), 'rubber',
                            name='ws_seal', closed_profile=False, caps=False, flip=True, h=0.06), True)

    # ------------------------------------------------------------------ door handles with recess cups
    HANDLES = LY.HANDLES

    def handle_holes(self):
        """ellipse polygons (side chart) to be cut out of the door panels"""
        return [affinity.scale(shapely.geometry.Point(c).buffer(1.0, 24), 0.088, 0.046) for c in self.HANDLES]

    def handles(self):
        for (cx, cz) in self.HANDLES:
            a, b, D = 0.088 - 0.002, 0.046 - 0.002, 0.024
            rr = np.linspace(1.0, 0.0, 7)[:, None]; th = np.linspace(0, 2 * np.pi, 28, endpoint=False)[None, :]
            u = cx + a * rr * np.cos(th); v = cz + b * rr * np.sin(th)
            P = SIDE_R.to3d(np.stack([u, v], -1)); N = surf.normal(P)
            d = D * (1 - rr ** 2.6) * np.ones_like(u)
            G = P - N * d[..., None]
            self.add(grid(G, 'paint', 'Body', 'handle_cup', closed_v=True), True)
            # grip bar
            xs = np.linspace(cx - 0.132, cx + 0.132, 15)
            P, N = skin_curve(SIDE_R, np.stack([xs, np.full_like(xs, cz)], -1), 0.02)
            t = np.linspace(-1, 1, len(P))
            lift = 0.006 + 0.022 * (1 - np.abs(t) ** 4)
            path = P + N * lift[:, None]
            sc = 0.55 + 0.45 * (1 - np.abs(t) ** 6)
            self.add(sweep(path, rounded_rect(0.030, 0.015, 0.006, 3), 'chrome', name='handle', normals=N, scale=sc), True)
            # key cylinder / lock button
            if cx < 2.5:
                c = SIDE_R.to3d(np.array([[cx + 0.118, cz + 0.004]]))[0]; n = surf.normal(c[None])[0]
                self.add(disc(0.009, 'black_plastic', name='lockbtn', n=10, origin=c + n * 0.021, R=frame_from(n)), True)

    # ------------------------------------------------------------------ mirrors
    def mirrors(self):
        # housing: lofted superellipse sections along the lateral axis
        c = np.array([1.655, 1.035, 1.318])
        yaw = 14.0
        ys = np.linspace(-0.105, 0.105, 13)
        sec = []
        for y in ys:
            t = y / 0.105
            w = 0.060 * (1 - 0.35 * abs(t) ** 2.5) * (1 - 0.55 * max(t, 0) ** 4)     # half depth (x)
            hh = 0.078 * (1 - 0.25 * abs(t) ** 3) * (1 - 0.35 * max(t, 0) ** 4)      # half height
            a = np.linspace(0, 2 * np.pi, 20, endpoint=False)
            ca, sa = np.cos(a), np.sin(a)
            n = 3.0
            px = w * np.sign(ca) * np.abs(ca) ** (2 / n) - 0.010 * t * t
            pz = hh * np.sign(sa) * np.abs(sa) ** (2 / n)
            sec.append(np.stack([px, np.full_like(px, y), pz], -1))
        P = np.array(sec)
        # open the rear face: push the rear-facing half back to a flat rim so that the glass sits in a recess
        Rm = rot('z', -yaw)
        shell = grid(P, 'paint', 'Body', 'mirror_shell', closed_v=True, crease=60)
        caps = []
        for i, fl in ((0, False), (len(ys) - 1, True)):
            ring = P[i]; V = np.concatenate([ring, ring.mean(0)[None]]); m = len(ring)
            T = np.stack([np.arange(m), (np.arange(m) + 1) % m, np.full(m, m)], -1)
            caps.append(mk(V, T, 'paint', 'Body', 'mirror_shell', flip=fl))
        hs = merge_parts([shell] + caps, 'paint', 'Body', 'mirror_shell')
        hs = xform(hs, R=Rm, t=c)
        self.add(hs, True)
        # black lower skirt + stalk
        sk_ = rbox((0.085, 0.19, 0.022), 'black_plastic', name='mirror_base', r=0.009, origin=(0.0, 0.0, -0.079))
        self.add(xform(sk_, R=Rm, t=c), True)
        foot = SIDE_R.to3d(np.array([[1.575, 1.185]]))[0]
        path = np.array([foot + [0, -0.02, 0], foot + [0.004, 0.035, 0.012], c + Rm @ np.array([-0.005, -0.075, -0.082]), c + Rm @ np.array([0.0, -0.03, -0.084])])
        path = smooth_poly3(path, 6)
        self.add(sweep(path, rounded_rect(0.060, 0.030, 0.012, 3), 'black_plastic', name='mirror_stalk', up=(1, 0, 0)), True)
        # mirror glass (separate flat face, faces rearwards and slightly inboard) and dark bezel behind it
        g = rounded_rect(0.172, 0.118, 0.022, 5)
        V = np.stack([np.full(len(g), 0.0), g[:, 0], g[:, 1]], -1)
        Vc = np.concatenate([V, [[0, 0, 0]]]); m = len(g)
        T = np.stack([np.arange(m), (np.arange(m) + 1) % m, np.full(m, m)], -1)
        Rg = rot('z', -yaw + 6.0)
        gl = mk(Vc, T, 'mirror', 'Details', 'mirror_glass_R')
        gl = xform(gl, R=Rg, t=c + Rm @ np.array([0.0690, -0.004, 0.0]))
        gl.N[:] = Rg @ np.array([1.0, 0, 0])
        self.add(gl)
        gll = gl.mirrored('mirror_glass_L')
        self.add(gll)
        bez = rbox((0.012, 0.196, 0.142), 'black_plastic', name='mirror_bezel', r=0.005)
        self.add(xform(bez, R=Rm, t=c + Rm @ np.array([0.052, -0.002, 0.0])), True)
        # side repeater (amber) along the outer front edge of the housing
        ys2 = np.linspace(-0.02, 0.098, 8)
        pth = np.array([c + Rm @ np.array([-0.058 * (1 - 0.35 * abs(y / 0.105) ** 2.5) * (1 - 0.55 * max(y / 0.105, 0) ** 4) - 0.010 * (y / 0.105) ** 2 - 0.0005, y, 0.004]) for y in ys2])
        rep = sweep(pth, rounded_rect(0.012, 0.004, 0.0015, 2), 'lens_amber', 'Glass', 'repeater_R', up=(-1, 0, 0))
        self.lens_piece(rep, True)
        self.mirror_c = c; self.mirror_n = Rg @ np.array([1.0, 0, 0])

    # ------------------------------------------------------------------ wipers
    def wipers(self):
        def blade(y0, y1, piv_y):
            ys = np.linspace(y0, y1, 12)
            pts = np.stack([LY.cowl_x(ys, 0.078) + 0.040, ys], -1)
            P, N = skin_curve(TOP, pts, 0.05, 0.0)
            path = P + N * 0.016
            out = [sweep(path, np.array([(-0.004, 0.0), (0.004, 0.0), (0.006, 0.006), (0.0, 0.012), (-0.006, 0.006)]) - [0, 0.012], 'rubber',
                         name='wiper_blade', normals=N)]
            out.append(sweep(path[2:-2] + N[2:-2] * 0.004, rounded_rect(0.010, 0.006, 0.002, 2), 'black_plastic', name='wiper_blade', normals=N[2:-2]))
            mid = path[len(path) // 2] + N[len(path) // 2] * 0.010
            pv = TOP.to3d(np.array([[LY.cowl_x(piv_y, 0.045), piv_y]]))[0]; pn = surf.normal(pv[None])[0]
            arm = np.array([pv + pn * 0.022, pv + pn * 0.030 + (mid - pv) * 0.3, mid + N[len(path) // 2] * 0.012, mid])
            arm = smooth_poly3(arm, 5)
            out.append(sweep(arm, rounded_rect(0.016, 0.007, 0.002, 2), 'black_plastic', name='wiper_arm', up=pn,
                             scale=np.linspace(1.3, 0.7, len(arm))))
            out.append(xform(lathe([(0.0, 0.028), (0.011, 0.026), (0.014, 0.0)], 'black_plastic', name='wiper_pivot', n=12), R=frame_from(pn), t=pv))
            return out
        self.add(blade(-0.02, 0.66, 0.70))
        self.add(blade(-0.70, -0.08, -0.02))

    # ------------------------------------------------------------------ spoiler, antenna
    def spoiler(self):
        HWS = 0.600
        X0 = 4.607
        def edge(y):
            t = abs(y) / HWS
            zroof = float(TOP.to3d(np.array([[X0, y]]))[0, 2])
            ze = zroof - 0.042                                      # trailing edge height (droops with the roof crown)
            xe = 4.898 - 0.075 * t ** 2.6                           # trailing edge (plan curvature)
            return t, zroof, xe, ze
        ys = np.concatenate([-np.linspace(HWS, 0.0, 15)[:-1], np.linspace(0.0, HWS, 15)])
        sec = []
        for y in ys:
            t, zroof, xe, ze = edge(y)
            zb = ze - 0.024
            xr = float(surf.RO_.to3d(np.array([[y, zb]]))[0, 0])    # rear skin under the spoiler root
            th = 0.016
            top = [(X0, zroof - 0.006), (X0 + 0.012, zroof + 0.003), (X0 + 0.09, zroof - 0.002), (0.45 * X0 + 0.55 * xe, 0.45 * zroof + 0.55 * ze + 0.012),
                   (xe - 0.03, ze + 0.011), (xe, ze + 0.004)]
            bot = [(xe, ze + 0.004 - th), (xe - 0.03, ze - th - 0.004), (xr + 0.055, zb), (xr + 0.012, zb + 0.004), (xr - 0.03, zb + 0.024)]
            pr = smooth_poly([(top[0][0], top[0][1], 'c'), top[1], top[2], top[3], top[4], (top[5][0], top[5][1], 'c'), (bot[0][0], bot[0][1], 'c'),
                              bot[1], bot[2], bot[3], bot[4]], n=3)
            sec.append(np.stack([pr[:, 0], np.full(len(pr), y), pr[:, 1]], -1))
        P = np.array(sec)
        parts = [grid(P, 'paint', 'Body', 'spoiler', crease=50, flip=True)]
        for i, fl in ((0, True), (len(ys) - 1, False)):
            ring = P[i]; V = np.concatenate([ring, ring.mean(0)[None]]); m = len(ring)
            T = np.stack([np.arange(m - 1), np.arange(1, m), np.full(m - 1, m)], -1)
            parts.append(mk(V, T, 'paint', 'Body', 'spoiler', flip=fl))
        self.add(merge_parts(parts, 'paint', 'Body', 'spoiler'))
        # high-mounted stop lamp under the trailing edge
        ys2 = np.linspace(-0.16, 0.16, 9)
        ed = np.array([edge(y) for y in ys2])
        pth = np.stack([ed[:, 2] - 0.003, ys2, ed[:, 3] - 0.004], -1)
        self.lens_piece(sweep(pth, rounded_rect(0.012, 0.012, 0.003, 2), 'lens_red', 'Glass', 'stop_high', up=(0, 0, 1)))
        # shark-fin antenna
        xs = np.linspace(0, 1, 12)
        sec = []
        for u in xs:
            x = 4.27 + 0.19 * u
            hgt = 0.050 * (np.sin(np.pi * min(u * 1.25, 1.0) / 2) ** 0.8) * (1 - 0.35 * max(u - 0.8, 0) / 0.2)
            hgt = max(hgt * 1.63, 0.002)
            w = 0.028 * np.sin(np.pi * (0.08 + 0.92 * u)) ** 0.6 * (1 - 0.3 * u) + 0.002
            zr = float(TOP.to3d(np.array([[x, 0.0]]))[0, 2]) - 0.002
            a = np.linspace(0, np.pi, 9)
            sec.append(np.stack([np.full(9, x), w * np.cos(a), zr + hgt * np.sin(a) ** 0.8], -1))
        self.add(grid(np.array(sec), 'paint', 'Body', 'antenna', crease=60, flip=True))

    # ------------------------------------------------------------------ number plates
    def plates(self):
        w, hgt = 0.330, 0.165
        def plate(c, n, name):
            R = frame_from(n, (0, 1, 0) if n[0] < 0 else (0, -1, 0))
            # local x = plate right as seen by a viewer, local y = up
            xl = R[:, 0]; yl = np.cross(n, xl)
            if yl[2] < 0: yl = -yl; xl = -xl
            Rm = np.stack([xl, yl, n], 1)
            V = np.array([(-w / 2, -hgt / 2, 0), (w / 2, -hgt / 2, 0), (w / 2, hgt / 2, 0), (-w / 2, hgt / 2, 0)])
            p = mk(V, [(0, 1, 2), (0, 2, 3)], 'plate', 'Details', name)
            # uv per vertex (mk may reorder: recompute from positions)
            p.uv = np.stack([p.V[:, 0] / w + 0.5, p.V[:, 1] / hgt + 0.5], -1)
            p = xform(p, R=Rm, t=c + n * 0.004)
            back = rbox((w + 0.012, hgt + 0.012, 0.006), 'black_plastic', name=name + '_frame', r=0.003)
            return [p, xform(back, R=Rm, t=c)]
        # front
        cf = FO_.to3d(np.array([[0.0, 0.468]]))[0]
        self.add(plate(np.array([0.010, 0.0, cf[2]]), unit(np.array([-1.0, 0, 0.06])), 'plate_front'))
        bracket = rbox((0.05, 0.30, 0.12), 'black_plastic', name='plate_bracket', r=0.006)
        self.add(xform(bracket, t=np.array([0.040, 0.0, cf[2]])))
        cr = RO_.to3d(np.array([[0.0, 1.032]]))[0]
        nr = surf.normal(cr[None])[0]
        self.add(plate(cr + nr * 0.006, unit(nr), 'plate_rear'))
        self.plate_pos = (cf, cr)

    # ------------------------------------------------------------------ grille
    def grille(self):
        Fr = self.sk.Fr
        op = Fr['front_opening']
        lamp_low = Fr['lamp_low_R']
        # backing surface well behind the opening
        back = skin_part(FRONT, biggest(op.buffer(0.03)), 'black_matte', 'Details', 'grille_back', None, h=0.12, ang=14, tol=0.002)
        self.add(offset_part(back, 0.075))
        # frame: dark-chrome bezel lining the opening, returning 70 mm inwards
        ring = np.asarray(op.buffer(-0.001).exterior.coords)[:-1]
        prof = np.array([(-0.004, 0.002), (0.004, 0.0035), (0.011, 0.001), (0.013, -0.012), (0.016, -0.075)])
        fr = ring_sweep(FRONT, np.asarray(op.buffer(-0.001).simplify(0.0015).exterior.coords)[:-1], prof, 'dark_chrome', name='grille_frame', h=0.035)
        self.add(fr)
        # blocks: rows of forward-leaning blocks with satin caps, mirrored about the centreline
        gm = op.difference(lamp_low.buffer(0.004)).difference(mirror_s(lamp_low).buffer(0.004)).buffer(-0.016)
        gm = biggest(gm)
        rows = [(0.975, 0.888), (0.874, 0.787), (0.773, 0.688), (0.674, 0.592), (0.578, 0.500), (0.486, 0.412)]
        blocks = []; caps = []
        emblem = shapely.geometry.Point(0, 0.925).buffer(1.0, 24)
        emblem = affinity.scale(emblem, 0.092, 0.058)
        for ri, (z1, z0) in enumerate(rows):
            n_half = [4, 5, 6, 6, 5, 5][ri]
            pitch = [0.150, 0.136, 0.118, 0.110, 0.112, 0.105][ri]
            off = 0.0 if ri % 2 == 0 else 0.5
            lean = 0.030
            for k in range(-1, n_half + 2):
                y0 = (k + off) * pitch + 0.007; y1 = y0 + pitch - 0.014
                if y1 <= 0.004: continue
                y0c = max(y0, 0.005)
                # parallelogram leaning outwards towards the top
                quad = [(y0c - lean * 0.0, z0), (y1, z0), (y1 + lean, z1), (y0c + lean, z1)]
                # express in chart s coordinates
                q = LY.fpts(dense(quad + [quad[0]], 0.02))
                pg = biggest(Polygon(q).buffer(0)).intersection(gm)
                if ri == 0:
                    pg = pg.difference(emblem.buffer(0.012))
                pg = biggest(pg)
                if pg.is_empty or pg.area < 0.0008: continue
                pg = biggest(round_corners(pg, 0.003, 0.0).simplify(0.0022))
                if pg.is_empty: continue
                blocks.append(pg)
                # bright bar on the upper lip of the block
                bw = y1 - y0c
                zc1 = z1 - 0.007; zc0 = z1 - 0.030
                ca = y0c + 0.16 * bw; cb = y0c + 0.80 * bw
                cq = LY.fpts(dense([(ca + lean * 0.70, zc0), (cb + lean * 0.70, zc0), (cb + lean * 0.93, zc1), (ca + lean * 0.93, zc1), (ca + lean * 0.70, zc0)], 0.02))
                cp = biggest(Polygon(cq).buffer(0)).intersection(pg.buffer(-0.003))
                cp = biggest(cp)
                if not cp.is_empty and cp.area > 0.0003:
                    caps.append(cp.simplify(0.002))
        def build(polys, mat, name, front_w, depth, bevel):
            out = []
            for pg in polys:
                for sgn in (1, -1):
                    g = pg if sgn > 0 else mirror_s(pg)
                    pr = prism(g, depth, mat, name=name, bevel=bevel, back=False)
                    # tilt: the lower edge of each block sits deeper than its upper edge (louvre look)
                    zc = g.centroid.y; zh = max(g.bounds[3] - g.bounds[1], 1e-3)
                    tilt = (pr.V[:, 1] - zc) / zh
                    pr.V[:, 2] = pr.V[:, 2] + front_w + 0.014 * tilt
                    out.append(on_skin(pr, FRONT))
            return out
        self.add(merge_parts(build(blocks, 'grille_dark', 'grille_block', -0.022, 0.050, 0.004), 'grille_dark', 'Details', 'grille_blocks'))
        self.add(merge_parts(build(caps, 'chrome', 'grille_cap', -0.0105, 0.010, 0.0015), 'chrome', 'Details', 'grille_caps'))
        # blank emblem boss (plain oval, no logo)
        eb = prism(round_corners(emblem, 0.0, 0.0), 0.030, 'black_gloss', name='emblem_blank', bevel=0.006, back=False)
        eb.V[:, 2] += -0.004
        self.add(on_skin(eb, FRONT))
        erim = np.asarray(emblem.exterior.coords)
        self.add(skin_sweep(FRONT, erim, half_round(0.010, 0.006, 4), 'dark_chrome', name='emblem_rim', h=0.02, closed_path=True, offset=-0.004, caps=False))
        # lower slats below the plate
        for z in (0.385, 0.345, 0.305, 0.272):
            hw = np.interp(z, [0.26, 0.34, 0.53], [0.465, 0.505, 0.565])
            ys = np.linspace(-hw, hw, 24)
            pts = LY.fpts(np.stack([ys, np.full_like(ys, z)], -1))
            self.add(skin_sweep(FRONT, pts, rounded_rect(0.016, 0.022, 0.004, 2), 'grille_dark', name='grille_slat', h=0.05, offset=-0.040))
        # radar / camera pod in the centre of the grille (plain)
        c = FO_.to3d(np.array([[0.0, 0.775]]))[0]
        self.add(xform(lathe([(0.0, 0.0), (0.012, 0.0), (0.014, -0.006)], 'black_gloss', name='sensor', n=12), R=frame_from((-1, 0, 0)), t=c + [-0.0, 0, 0] + np.array([0.012, 0, 0])))

    # ------------------------------------------------------------------ front lamps
    def front_lamps(self):
        Fr = self.sk.Fr
        up = Fr['lamp_up_R']; low = Fr['lamp_low_R']
        # housings (dark, behind the clear covers)
        hb = skin_part(FRONT, biggest(up.buffer(0.012)), 'lamp_black', 'Details', 'lamp_up_back', None, h=0.06)
        self.add(offset_part(hb, 0.052), True)
        hb2 = skin_part(FRONT, biggest(low.buffer(0.012)), 'lamp_black', 'Details', 'lamp_low_back', None, h=0.06)
        self.add(offset_part(hb2, 0.045), True)
        # inner walls of the lamp openings
        for g, nm, d in ((up, 'lamp_up_wall', 0.052), (low, 'lamp_low_wall', 0.045)):
            ring = np.asarray(g.buffer(-0.0015).exterior.coords)
            self.add(ring_sweep(FRONT, ring, np.array([(0.0, -0.001), (0.004, -d)]), 'dark_chrome', name=nm, h=0.03), True)
        # three projector modules in the upper lamp (the inner end is too slim, so they sit towards the outer end)
        s0 = LY.s_of(0.60, 1.0); s1 = LY.s_of(0.873, 0.99)
        for i, f in enumerate((0.30, 0.62, 0.94)):
            s = s0 + (s1 - s0) * f + 0.0
            z = 0.996 + 0.004 * f
            c = FRONT.to3d(np.array([[s, z]]))[0]; n = surf.normal(c[None])[0]
            R = frame_from(n, (0, 0, 1))
            bez = lathe([(0.0225, -0.004), (0.0205, -0.012), (0.0200, -0.040), (0.016, -0.046), (0.0, -0.046)], 'reflector', name='projector', n=4, crease=30, flip=True)
            bez = xform(bez, R=R @ rot('z', 45), t=c)
            self.add(bez, True)
            lens = lathe([(0.0, -0.0155), (0.008, -0.0165), (0.0135, -0.020), (0.0155, -0.026)], 'lens_clear', 'Glass', 'headlamp_%d' % i, n=12, crease=60)
            self.lens_piece(xform(lens, R=R, t=c), True)
            cup = lathe([(0.0158, -0.026), (0.016, -0.044)], 'lamp_black', name='projector_cup', n=12)
            self.add(xform(cup, R=R, t=c), True)
        # DRL light guide along the lower edge of the upper lamp + amber turn strip just above it
        tip = LY.spts([LY.LAMP_TIP])[0]
        bot = np.concatenate([LY.fpts(dense([(0.585, 0.940), (0.75, 0.953), (0.873, 0.962)], 0.01)), LY.spts(dense([(0.34, 0.974), (0.45, 0.992), (0.58, 1.010)], 0.01))])
        drl = bot + [0.0, 0.0075]
        self.lens_piece(skin_sweep(FRONT, drl, rounded_rect(0.007, 0.006, 0.002, 2), 'lens_clear', 'Glass', 'drl', h=0.035, offset=-0.012), True)
        turn = bot[2:-2] + [0.0, 0.0165]
        self.lens_piece(skin_sweep(FRONT, turn, rounded_rect(0.006, 0.005, 0.0015, 2), 'lens_amber', 'Glass', 'turn_front', h=0.035, offset=-0.016), True)
        # chrome line under the upper lamp, running into the grille shoulder
        ch = np.concatenate([LY.fpts(dense([(0.50, 0.985), (0.585, 0.938), (0.75, 0.951), (0.873, 0.960)], 0.01)), LY.spts(dense([(0.34, 0.972), (0.45, 0.990), (0.60, 1.012)], 0.01))])
        self.add(skin_sweep(FRONT, ch, half_round(0.007, 0.004, 3), 'chrome', name='lamp_chrome', h=0.03, offset=0.0), True)
        # lower lamp zone: three stepped slim LED bars
        bars = [((0.615, 0.922), (0.845, 0.940)), ((0.575, 0.878), (0.800, 0.893)), ((0.565, 0.832), (0.735, 0.842))]
        for i, (a, b) in enumerate(bars):
            pts = LY.fpts(dense([a, b], 0.02))
            self.add(skin_sweep(FRONT, pts, rounded_rect(0.030, 0.014, 0.004, 2), 'satin', name='led_bar', h=0.03, offset=-0.022), True)
            self.lens_piece(skin_sweep(FRONT, pts[1:-1], rounded_rect(0.018, 0.004, 0.001, 2), 'lens_clear', 'Glass', 'cornering_%d' % i, h=0.03, offset=-0.013), True)

    # ------------------------------------------------------------------ corner intakes
    def intakes(self):
        fang = self.sk.Fr['fang_R']
        back = skin_part(FRONT, biggest(fang.buffer(0.01)), 'black_matte', 'Details', 'fang_back', None, h=0.06)
        self.add(offset_part(back, 0.055), True)
        ring = np.asarray(fang.buffer(-0.001).exterior.coords)
        self.add(ring_sweep(FRONT, ring, np.array([(0.0, -0.0005), (0.006, -0.055)]), 'black_plastic', name='fang_wall', h=0.03), True)
        # chrome blade along the outer edge (front elevation points -> chart)
        blade = LY.fpts(dense(smooth_poly([(0.738, 0.652), (0.798, 0.598), (0.870, 0.490), (0.894, 0.380), (0.889, 0.266)], n=8), 0.01))
        bl_ = LineString(blade).intersection(fang.buffer(0.010))
        if bl_.geom_type != 'LineString':
            bl_ = max(bl_.geoms, key=lambda g: g.length)
        blade = np.asarray(bl_.coords)
        self.add(skin_sweep(FRONT, blade, np.array([(-0.011, 0.0), (-0.009, 0.005), (0.004, 0.006), (0.009, 0.0), (0.004, -0.02), (-0.009, -0.02)]), 'chrome',
                            name='fang_blade', h=0.025, offset=0.001), True)
        # horizontal fins
        for z in (0.305, 0.345, 0.385, 0.43, 0.48, 0.53):
            ln = LineString(LY.fpts([(0.60, z), (0.95, z)])).intersection(fang.buffer(-0.006))
            if ln.is_empty or ln.geom_type != 'LineString': continue
            pts = np.asarray(ln.coords)
            self.add(skin_sweep(FRONT, pts, rounded_rect(0.006, 0.020, 0.002, 2), 'black_plastic', name='fang_fin', h=0.03, offset=-0.030), True)
        # LED fog lamp
        c = FO_.to3d(np.array([[0.838, 0.470]]))[0]; n = surf.normal(c[None])[0]
        R = frame_from(n, (0, 0, 1))
        self.add(xform(rbox((0.040, 0.050, 0.030), 'reflector', name='fog_body', r=0.006), R=R, t=c - n * 0.036), True)
        fl = prism(Polygon(rounded_rect(0.032, 0.040, 0.006, 3)), 0.004, 'lens_clear', 'Glass', 'fog', back=False)
        self.lens_piece(xform(fl, R=R, t=c - n * 0.019), True)

    # ------------------------------------------------------------------ rear lamps and garnish
    def rear_lamps(self):
        Re = self.sk.Re
        wing = Re['lamp_wing_R']; outer = Re['lamp_outer_R']
        s_tg = wing.bounds[2]
        # split the wing: red upper part, lower clear strip (turn outboard, reverse inboard)
        zsplit = lambda s: 1.098 + 0.004 * (s - 0.3)
        strip = box(0.265, 1.0, 1.0, 1.101).intersection(wing)
        red = biggest(wing.difference(strip.buffer(0.0012)))
        strip = biggest(strip)
        smid = 0.385
        amber = biggest(strip.intersection(box(smid + 0.0012, 0, 1, 2)))
        clear = biggest(strip.intersection(box(0, 0, smid - 0.0012, 2)))
        for g, mat, nm in ((red, 'lens_red', 'tail_wing'), (outer, 'lens_red', 'tail_outer'), (amber, 'lens_amber', 'turn_rear'), (clear, 'lens_clear', 'reverse')):
            g = biggest(g.buffer(-0.0015))
            self.lens_piece(skin_part(REAR, g, mat, 'Glass', nm, None, h=0.06), True)
        # housings behind
        for g, nm in ((wing, 'tail_wing_back'), (outer, 'tail_outer_back')):
            hb = skin_part(REAR, biggest(g.buffer(0.01)), 'lamp_black', 'Details', nm, None, h=0.07)
            self.add(offset_part(hb, 0.030), True)
            ring = np.asarray(g.buffer(-0.0008).exterior.coords)
            self.add(ring_sweep(REAR, ring, np.array([(0.0, -0.0008), (0.003, -0.030)]), 'lamp_black', name=nm + '_wall', h=0.03), True)
        # parallelogram LED elements behind the red lens (rear elevation coordinates)
        rows = [1.262, 1.205, 1.148]
        for r, z in enumerate(rows):
            for k in range(3):
                y1 = 0.705 - k * 0.105 - r * 0.010; ln = [0.085, 0.085, 0.105][k]
                y0 = y1 - ln
                sk_ = 0.022
                quad = [(y0 - sk_, z - 0.019), (y1 - sk_, z - 0.019), (y1, z + 0.019), (y0, z + 0.019)]
                pg = biggest(Polygon(LY.rpts(dense(quad + [quad[0]], 0.02))).buffer(0)).intersection(red.buffer(-0.006))
                pg = biggest(pg)
                if pg.is_empty or pg.area < 0.0006: continue
                pr = prism(pg.simplify(0.002), 0.012, 'red_inner', name='tail_led', bevel=0.003, back=False)
                pr.V[:, 2] += -0.010
                self.add(on_skin(pr, REAR), True)
        for r, z in enumerate((1.262, 1.200, 1.140)):
            s0 = s_tg + 0.012; s1 = min(0.675 - r * 0.045, 0.69)
            quad = [(s0, z - 0.020 - 0.0), (s1 - 0.01, z - 0.020 + 0.012), (s1, z + 0.020 + 0.010), (s0, z + 0.020)]
            pg = biggest(Polygon(quad).intersection(outer.buffer(-0.006)))
            if pg.is_empty or pg.area < 0.0006: continue
            pr = prism(pg.simplify(0.002), 0.012, 'red_inner', name='tail_led', bevel=0.003, back=False)
            pr.V[:, 2] += -0.010
            self.add(on_skin(pr, REAR), True)
        # chrome band across the tailgate, running over the lamps (gull-wing dip towards the centre)
        ss = np.linspace(-0.705, 0.705, 90)
        zz = 1.3285 - 0.020 * (1 - sstep(np.abs(ss), 0.20, 0.31)) - 0.016 * sstep(np.abs(ss), 0.62, 0.705)
        self.add(skin_sweep(REAR, np.stack([ss, zz], -1), half_round(0.013, 0.0065, 4), 'chrome', name='rear_band', h=0.03, offset=0.0005))
        # plain boss in the centre of the band (blank emblem area)
        c = REAR.to3d(np.array([[0.0, 1.300]]))[0]; n = surf.normal(c[None])[0]
        self.add(xform(lathe([(0.0, 0.007), (0.030, 0.006), (0.040, 0.001), (0.042, -0.004)], 'black_gloss', name='rear_boss', n=20), R=frame_from(n, (0, 1, 0)) @ np.diag([1.25, 0.8, 1.0]), t=c))
        # reflectors in the bumper
        rf = self.sk.Re['reflector_R']
        p = skin_part(REAR, biggest(rf.buffer(-0.001)), 'red_refl', 'Details', 'reflector', None, h=0.05)
        self.add(offset_part(p, 0.002), True)
        # number-plate lamp housing / tailgate handle recess under the garnish
        c = RO_.to3d(np.array([[0.0, 1.135]]))[0]; n = surf.normal(c[None])[0]
        self.add(xform(rbox((0.30, 0.020, 0.016), 'black_plastic', name='plate_lamp', r=0.005), R=frame_from(n, (0, 1, 0)), t=c + n * 0.006))

    # ------------------------------------------------------------------ arches, underbody, exhaust
    def underside(self):
        # wheel-arch liners
        for xc, nm in ((XF, 'liner_F'), (XR, 'liner_R')):
            ang = np.radians(np.linspace(-28, 208, 28))
            yy = np.array([0.58, 0.70, 0.80, 0.868])
            rr = np.array([ARCH_R + 0.012, ARCH_R + 0.012, ARCH_R + 0.006, ARCH_R - 0.001])
            P = np.zeros((len(ang), len(yy), 3))
            P[..., 0] = xc + rr[None, :] * np.cos(ang)[:, None]
            P[..., 1] = yy[None, :]
            P[..., 2] = WHEEL_R + rr[None, :] * np.sin(ang)[:, None]
            self.add(grid(P, 'underbody', name=nm), True)
            # inner wall of the wheel house
            V = np.concatenate([P[:, 0, :], [[xc, 0.58, WHEEL_R - 0.19]]]); m = len(ang)
            T = np.stack([np.arange(m - 1), np.full(m - 1, m), np.arange(1, m)], -1)
            self.add(mk(V, T, 'underbody', name=nm + '_wall'), True)
        # underbody plate following the lower edge of the body
        xs = np.linspace(0.30, 4.72, 60)
        ys = SIDE_R.to3d(np.stack([xs, np.full_like(xs, 0.235)], -1))[:, 1] - 0.012
        zf = lambda x: 0.200 + 0.045 * sstep(0.75 - x, 0.0, 0.7) + 0.075 * sstep(x, 4.35, 4.95)
        fr = FRONT.to3d(np.stack([np.linspace(0.62, -0.62, 40), np.full(40, 0.26)], -1))
        re = REAR.to3d(np.stack([np.linspace(-0.50, 0.50, 30), np.full(30, 0.33)], -1))
        out = np.concatenate([np.stack([xs, ys], -1), np.stack([re[::-1, 0] - 0.015, re[::-1, 1]], -1)[::-1], np.stack([xs[::-1], -ys[::-1]], -1),
                              np.stack([fr[::-1, 0] + 0.015, fr[::-1, 1]], -1)[::-1]])
        pg = biggest(Polygon(out).buffer(0))
        for xc in (XF, XR):
            for sg in (1, -1):
                pg = pg.difference(box(xc - ARCH_R - 0.012, sg * 0.58 if sg > 0 else -2, xc + ARCH_R + 0.012, 2 if sg > 0 else -0.58))
        pg = biggest(pg)
        V2, T = tri_poly(pg, h=0.30)
        V = np.stack([V2[:, 0], V2[:, 1], zf(V2[:, 0])], -1)
        self.add(mk(V, T[:, ::-1], 'underbody', name='underbody'))
        self.under_poly = pg
        # sill closing strips between the plate and the door bottoms are covered by the body flanges
        # exhaust: silencer + downturned tail pipe (hidden behind the bumper, as on the real car)
        self.add(xform(lathe([(0.0, -0.26), (0.085, -0.25), (0.095, -0.20), (0.095, 0.20), (0.085, 0.25), (0.0, 0.26)], 'steel', name='silencer', n=14),
                       R=rot('x', 90) @ np.diag([1.0, 0.72, 1.0]) , t=(4.55, 0.18, 0.245)))
        pipe = smooth_poly3(np.array([(4.50, 0.43, 0.245), (4.62, 0.47, 0.24), (4.72, 0.48, 0.225), (4.77, 0.48, 0.185)]), 5)
        self.add(sweep(pipe, ellipse(0.028, 0.028, 10), 'steel', name='tailpipe', up=(0, 1, 0)))
        # rear axle beam + front subframe hints (visible when looking under the car)
        self.add(xform(lathe([(0.035, -0.70), (0.035, 0.70)], 'underbody', name='axle', n=8), R=rot('x', 90), t=(XR + 0.02, 0, 0.30)))
        self.add(rbox((0.50, 0.90, 0.10), 'underbody', name='subframe', r=0.02, origin=(XF + 0.05, 0, 0.215)))
        # parking sensors (body colour)
        for (y, z) in ((0.78, 0.60),):
            for sg in (1, -1):
                c = FO_.to3d(np.array([[sg * y, z]]))[0]; n = surf.normal(c[None])[0]
                self.add(xform(disc(0.010, 'paint', 'Body', 'sensor_f', n=10), R=frame_from(n), t=c + n * 0.0012))
        for (y, z) in ((0.33, 0.47), (0.77, 0.60)):
            for sg in (1, -1):
                c = RO_.to3d(np.array([[sg * y, z]]))[0]; n = surf.normal(c[None])[0]
                self.add(xform(disc(0.010, 'paint', 'Body', 'sensor_r', n=10), R=frame_from(n), t=c + n * 0.0012))

    def calipers(self):
        for xc, tr in ((XF, surf.TRACK_F), (XR, surf.TRACK_R)):
            a = np.radians(np.linspace(20, 80, 7)) if xc == XF else np.radians(np.linspace(100, 160, 7))
            r = 0.142
            path = np.stack([xc + r * np.cos(a), np.full_like(a, tr / 2 - 0.030), WHEEL_R + r * np.sin(a)], -1)
            nr = np.stack([np.cos(a), np.zeros_like(a), np.sin(a)], -1)
            self.add(sweep(path, rounded_rect(0.085, 0.050, 0.012, 2), 'caliper', name='caliper', normals=nr), True)

    def build(self):
        self.mouldings(); self.handles(); self.mirrors(); self.wipers(); self.spoiler(); self.plates()
        self.grille(); self.front_lamps(); self.intakes(); self.rear_lamps(); self.underside(); self.calipers()
        return self.parts


def smooth_poly3(P, n=6):
    """Catmull-Rom through 3D points"""
    P = np.asarray(P, float); m = len(P); out = []
    for i in range(m - 1):
        p1, p2 = P[i], P[i + 1]
        p0 = P[i - 1] if i > 0 else p1; p3 = P[i + 2] if i + 2 < m else p2
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1][None])
    return np.concatenate(out)
