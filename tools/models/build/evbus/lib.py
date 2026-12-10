"""Procedural modelling helpers for the EV bus build (adapted from the city-bus build) (Blender 5.x as a module).

Vehicle frame used everywhere in the build scripts (Blender axes):
  +X = vehicle LEFT, -Y = vehicle FRONT, +Z = up, origin on the ground under the middle.
  "station" s = metres behind the front bumper face;  Y = s + FRONT.
glTF export (Y up) then gives +Z front, +X left, +Y up as the game expects.
"""
import bpy, bmesh, math, numpy as np
from mathutils import Matrix, Vector, geometry

LENGTH = 6.99
FRONT = -LENGTH / 2.0


def Y(s):
    return s + FRONT


# --------------------------------------------------------------------------- materials
MATS = {}
# name: (rgb, metallic, roughness, extras)
MATDEF = {
    'paint':        ((0.90, 0.90, 0.90), 0.0, 0.35, {}),
    'black_plastic': ((0.030, 0.031, 0.033), 0.0, 0.55, {'bump': 'grain'}),
    'black_gloss':  ((0.012, 0.012, 0.013), 0.0, 0.18, {}),
    'black_satin':  ((0.022, 0.023, 0.025), 0.0, 0.42, {}),
    'chassis':      ((0.028, 0.029, 0.031), 0.1, 0.50, {'bump': 'cast'}),
    'rubber':       ((0.018, 0.018, 0.018), 0.0, 0.80, {}),
    'rubber_flap':  ((0.022, 0.022, 0.022), 0.0, 0.72, {'bump': 'grain'}),
    'dark_grey':    ((0.095, 0.098, 0.103), 0.0, 0.58, {'bump': 'grain'}),
    'mid_grey':     ((0.21, 0.215, 0.22), 0.0, 0.60, {'bump': 'grain'}),
    'light_grey':   ((0.42, 0.43, 0.43), 0.0, 0.62, {'bump': 'grain'}),
    'headliner':    ((0.50, 0.50, 0.48), 0.0, 0.90, {'bump': 'fabric'}),
    'fabric':       ((0.105, 0.11, 0.12), 0.0, 0.92, {'bump': 'fabric'}),
    'fabric_light': ((0.21, 0.215, 0.225), 0.0, 0.92, {'bump': 'fabric'}),
    'carpet':       ((0.035, 0.036, 0.038), 0.0, 0.95, {'bump': 'fabric'}),
    'alu':          ((0.72, 0.73, 0.745), 1.0, 0.36, {'bump': 'brushed'}),
    'alu_rib':      ((0.74, 0.75, 0.765), 1.0, 0.33, {}),
    'alu_cast':     ((0.62, 0.63, 0.64), 1.0, 0.48, {'bump': 'cast'}),
    'alu_tread':    ((0.70, 0.71, 0.72), 1.0, 0.40, {'bump': 'tread'}),
    'steel':        ((0.55, 0.56, 0.57), 1.0, 0.36, {}),
    'steel_dark':   ((0.20, 0.205, 0.21), 1.0, 0.45, {}),
    'stainless':    ((0.74, 0.75, 0.76), 1.0, 0.22, {}),
    'zinc':         ((0.66, 0.67, 0.66), 1.0, 0.40, {}),
    'chrome':       ((0.92, 0.92, 0.92), 1.0, 0.06, {}),
    'chrome_dark':  ((0.34, 0.345, 0.35), 1.0, 0.16, {}),
    'silver_paint': ((0.44, 0.45, 0.47), 1.0, 0.30, {}),
    'bezel_grey':   ((0.36, 0.37, 0.38), 0.85, 0.34, {}),
    'wheel_silver': ((0.70, 0.71, 0.72), 0.6, 0.42, {}),
    'reflector':    ((0.95, 0.95, 0.95), 1.0, 0.10, {'bump': 'facet_fine'}),
    'amber_plastic': ((0.90, 0.36, 0.02), 0.0, 0.25, {'bump': 'facet'}),
    'red_plastic':  ((0.60, 0.015, 0.012), 0.0, 0.25, {'bump': 'facet'}),
    'white_plastic': ((0.80, 0.80, 0.78), 0.0, 0.30, {}),
    'lamp_white':   ((0.85, 0.86, 0.88), 0.0, 0.25, {'bump': 'facet'}),
    'yellow_plastic': ((0.85, 0.62, 0.04), 0.0, 0.3, {}),
    'blue_plastic': ((0.02, 0.10, 0.50), 0.0, 0.4, {}),
    'tank_white':   ((0.75, 0.76, 0.74), 0.0, 0.5, {}),
    'tyre':         ((0.020, 0.020, 0.021), 0.0, 0.82, {}),
    'heatshield':   ((0.50, 0.50, 0.49), 1.0, 0.55, {'bump': 'cast'}),
    'floor_wood':   ((0.25, 0.16, 0.09), 0.0, 0.7, {}),
    'screen':       ((0.01, 0.012, 0.016), 0.0, 0.12, {}),
    'seatbelt':     ((0.05, 0.05, 0.055), 0.0, 0.7, {'bump': 'fabric'}),
    'mirror':       ((0.9, 0.9, 0.9), 1.0, 0.05, {}),
    'skirt':        ((0.135, 0.14, 0.145), 0.0, 0.42, {}),
    'orange_pole':  ((0.85, 0.22, 0.02), 0.0, 0.30, {}),
    'yellow_grip':  ((0.85, 0.66, 0.03), 0.0, 0.55, {'bump': 'grain'}),
    'lining':       ((0.62, 0.63, 0.62), 0.0, 0.55, {'bump': 'grain'}),
    'lining_dark':  ((0.30, 0.31, 0.32), 0.0, 0.60, {'bump': 'grain'}),
    'ceiling':      ((0.72, 0.73, 0.72), 0.0, 0.70, {}),
    'light_strip':  ((0.95, 0.95, 0.93), 0.0, 0.25, {}),
    'floor_vinyl':  ((0.16, 0.165, 0.17), 0.0, 0.70, {'bump': 'dots'}),
    'floor_yellow': ((0.70, 0.52, 0.04), 0.0, 0.60, {'bump': 'dots'}),
    'moquette':     ((0.03, 0.12, 0.40), 0.0, 0.92, {'bump': 'fabric', 'pattern': 'moquette'}),
    'moquette_prio': ((0.32, 0.03, 0.08), 0.0, 0.92, {'bump': 'fabric', 'pattern': 'moquette'}),
    'stop_purple':  ((0.30, 0.04, 0.35), 0.0, 0.30, {}),
    'dash':         ((0.055, 0.058, 0.062), 0.0, 0.62, {'bump': 'grain'}),
    'dash_grey':    ((0.16, 0.165, 0.17), 0.0, 0.58, {'bump': 'grain'}),
    'fare_grey':    ((0.38, 0.40, 0.42), 0.2, 0.45, {}),
    'fare_white':   ((0.72, 0.73, 0.72), 0.0, 0.45, {}),
    'led_off':      ((0.012, 0.012, 0.012), 0.0, 0.20, {}),
    'roof_paint':   ((0.47, 0.49, 0.52), 0.55, 0.30, {}),
    'red_button':   ((0.62, 0.02, 0.02), 0.0, 0.30, {}),
    'pod_grey':     ((0.30, 0.31, 0.325), 0.7, 0.32, {}),
    'pod_dark':     ((0.035, 0.036, 0.04), 0.3, 0.30, {}),
    'mirror_white': ((0.74, 0.75, 0.76), 0.0, 0.32, {}),
    'cabinet':      ((0.66, 0.67, 0.66), 0.0, 0.45, {'bump': 'grain'}),
    'smile_white':  ((0.90, 0.91, 0.92), 0.0, 0.20, {}),
    'blue_sign':    ((0.02, 0.18, 0.62), 0.0, 0.35, {}),
}
GLASS = {
    'M_glass_window': ((0.03, 0.045, 0.042, 0.38), 0.02),
    'M_glass_clear':  ((0.25, 0.27, 0.28, 0.10), 0.02),
    'M_lens_red':     ((0.75, 0.02, 0.015, 0.72), 0.12),
    'M_lens_amber':   ((0.95, 0.35, 0.02, 0.72), 0.12),
    'M_lens_clear':   ((0.50, 0.52, 0.53, 0.22), 0.12),
}


def _bump_nodes(nt, kind, bsdf):
    N = nt.nodes; L = nt.links
    tc = N.new('ShaderNodeTexCoord')
    bump = N.new('ShaderNodeBump')
    if kind == 'grain':
        t = N.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = 900.0
        t.inputs['Detail'].default_value = 2.0
        L.new(tc.outputs['Object'], t.inputs['Vector'])
        bump.inputs['Strength'].default_value = 0.18; bump.inputs['Distance'].default_value = 0.0004
        L.new(t.outputs['Fac'], bump.inputs['Height'])
    elif kind == 'cast':
        t = N.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = 260.0
        t.inputs['Detail'].default_value = 3.0
        L.new(tc.outputs['Object'], t.inputs['Vector'])
        bump.inputs['Strength'].default_value = 0.22; bump.inputs['Distance'].default_value = 0.0008
        L.new(t.outputs['Fac'], bump.inputs['Height'])
    elif kind == 'fabric':
        t = N.new('ShaderNodeTexVoronoi'); t.inputs['Scale'].default_value = 520.0
        L.new(tc.outputs['Object'], t.inputs['Vector'])
        bump.inputs['Strength'].default_value = 0.55; bump.inputs['Distance'].default_value = 0.0012
        L.new(t.outputs['Distance'], bump.inputs['Height'])
    elif kind == 'brushed':
        mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (4.0, 4.0, 700.0)
        t = N.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = 3.0
        t.inputs['Detail'].default_value = 4.0
        L.new(tc.outputs['Object'], mp.inputs['Vector']); L.new(mp.outputs['Vector'], t.inputs['Vector'])
        bump.inputs['Strength'].default_value = 0.06; bump.inputs['Distance'].default_value = 0.0004
        L.new(t.outputs['Fac'], bump.inputs['Height'])
    elif kind == 'tread':   # raised lozenge anti-slip pattern
        t = N.new('ShaderNodeTexChecker'); t.inputs['Scale'].default_value = 110.0
        mp = N.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0.6, 0.5, 0.785)
        L.new(tc.outputs['Object'], mp.inputs['Vector']); L.new(mp.outputs['Vector'], t.inputs['Vector'])
        bump.inputs['Strength'].default_value = 0.9; bump.inputs['Distance'].default_value = 0.0015
        L.new(t.outputs['Fac'], bump.inputs['Height'])
    elif kind == 'dots':
        t = N.new('ShaderNodeTexVoronoi'); t.inputs['Scale'].default_value = 140.0
        t.feature = 'F1'
        L.new(tc.outputs['Object'], t.inputs['Vector'])
        mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.10; mr.inputs['From Max'].default_value = 0.16
        L.new(t.outputs['Distance'], mr.inputs['Value'])
        bump.inputs['Strength'].default_value = 0.5; bump.inputs['Distance'].default_value = 0.001
        L.new(mr.outputs['Result'], bump.inputs['Height'])
    elif kind == 'facet_fine':
        t = N.new('ShaderNodeTexVoronoi'); t.inputs['Scale'].default_value = 420.0
        L.new(tc.outputs['Object'], t.inputs['Vector'])
        bump.inputs['Strength'].default_value = 0.18; bump.inputs['Distance'].default_value = 0.0008
        L.new(t.outputs['Distance'], bump.inputs['Height'])
    elif kind == 'facet':
        t = N.new('ShaderNodeTexVoronoi'); t.inputs['Scale'].default_value = 190.0
        L.new(tc.outputs['Object'], t.inputs['Vector'])
        bump.inputs['Strength'].default_value = 0.5; bump.inputs['Distance'].default_value = 0.002
        L.new(t.outputs['Distance'], bump.inputs['Height'])
    L.new(bump.outputs['Normal'], bsdf.inputs['Normal'])


def mat(name):
    """Source (pre-bake) material by key from MATDEF, or a glass material by its final name."""
    if name in MATS:
        return MATS[name]
    if name in GLASS:
        rgba, rough = GLASS[name]
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = rgba
        b.inputs['Alpha'].default_value = rgba[3]
        b.inputs['Roughness'].default_value = rough
        b.inputs['Metallic'].default_value = 0.0
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        m.use_backface_culling = False
        MATS[name] = m
        return m
    rgb, metal, rough, ex = MATDEF[name]
    m = bpy.data.materials.new('src_' + name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1.0)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if name == 'paint':
        b.inputs['Coat Weight'].default_value = 0.6
        b.inputs['Coat Roughness'].default_value = 0.05
    if ex.get('bump'):
        _bump_nodes(nt, ex['bump'], b)
    if ex.get('pattern') == 'moquette':
        tc = nt.nodes.new('ShaderNodeTexCoord')
        n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 28.0; n1.inputs['Detail'].default_value = 3.0
        nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
        vo = nt.nodes.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 22.0
        nt.links.new(tc.outputs['Object'], vo.inputs['Vector'])
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
        c2 = tuple(min(1.0, c * 2.4 + 0.02) for c in rgb)
        c3 = tuple(c * 0.45 for c in rgb)
        mx.inputs['A'].default_value = (*c3, 1); mx.inputs['B'].default_value = (*c2, 1)
        mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.30; mr.inputs['From Max'].default_value = 0.75
        nt.links.new(n1.outputs['Fac'], mr.inputs['Value'])
        mx2 = nt.nodes.new('ShaderNodeMix'); mx2.data_type = 'RGBA'
        mx2.inputs['B'].default_value = (*rgb, 1)
        nt.links.new(mr.outputs['Result'], mx.inputs['Factor'])
        nt.links.new(vo.outputs['Distance'], mx2.inputs['Factor'])
        nt.links.new(mx.outputs['Result'], mx2.inputs['A'])
        nt.links.new(mx2.outputs['Result'], b.inputs['Base Color'])
    m['src_rgb'] = rgb; m['src_metal'] = metal; m['src_rough'] = rough
    MATS[name] = m
    return m


def image_mat(key, image_path, metal=0.0, rough=0.5, uvname='decal'):
    """Material whose base colour comes from an image through the UV layer `uvname`."""
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new('src_' + key)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    img = bpy.data.images.load(image_path)
    tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img; tn.name = 'decal_tex'
    tn.extension = 'EXTEND'
    uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = uvname
    nt.links.new(uv.outputs['UV'], tn.inputs['Vector'])
    nt.links.new(tn.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    m['src_metal'] = metal; m['src_rough'] = rough
    MATS[key] = m
    return m


# --------------------------------------------------------------------------- geometry container
class Geo:
    """Polygon soup with optional custom per-vertex normals and optional decal UVs."""

    def __init__(self, v=None, f=None, m=None, vn=None, duv=None):
        self.v = np.zeros((0, 3)) if v is None else np.asarray(v, dtype=np.float64).reshape(-1, 3)
        self.f = [] if f is None else [tuple(int(i) for i in p) for p in f]
        self.m = [] if m is None else list(m)      # material key per face
        self.vn = None if vn is None else np.asarray(vn, dtype=np.float64).reshape(-1, 3)
        self.duv = None if duv is None else np.asarray(duv, dtype=np.float64).reshape(-1, 2)  # per-vertex decal uv
        if self.f and not self.m:
            self.m = ['dark_grey'] * len(self.f)

    def copy(self):
        return Geo(self.v.copy(), list(self.f), list(self.m), None if self.vn is None else self.vn.copy(),
                   None if self.duv is None else self.duv.copy())

    def setmat(self, key):
        self.m = [key] * len(self.f)
        return self

    def xf(self, M):
        M = np.array(M)
        self.v = self.v @ M[:3, :3].T + M[:3, 3]
        if self.vn is not None:
            R = np.linalg.inv(M[:3, :3]).T
            n = self.vn @ R.T
            self.vn = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        if np.linalg.det(M[:3, :3]) < 0:
            self.f = [p[::-1] for p in self.f]
        return self

    def move(self, x=0.0, y=0.0, z=0.0):
        self.v = self.v + np.array([x, y, z])
        return self

    def rot(self, axis, deg, about=(0, 0, 0)):
        M = Matrix.Translation(about) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-Vector(about))
        return self.xf(M)

    def scale(self, sx, sy=None, sz=None):
        sy = sx if sy is None else sy; sz = sx if sz is None else sz
        return self.xf(np.diag([sx, sy, sz, 1.0]))

    def mirror(self):
        """Mirrored copy across the YZ plane (x -> -x)."""
        g = self.copy()
        return g.xf(np.diag([-1.0, 1.0, 1.0, 1.0]))

    def flip(self):
        self.f = [p[::-1] for p in self.f]
        if self.vn is not None:
            self.vn = -self.vn
        return self

    def __add__(self, o):
        return join([self, o])


def join(geos):
    geos = [g for g in geos if g is not None and len(g.f)]
    if not geos:
        return Geo()
    has_n = [g.vn is not None for g in geos]
    has_d = [g.duv is not None for g in geos]
    vs = []; fs = []; ms = []; ns = []; ds = []
    off = 0
    for g in geos:
        vs.append(g.v)
        fs.extend([tuple(i + off for i in p) for p in g.f])
        ms.extend(g.m)
        if any(has_n):
            ns.append(g.vn if g.vn is not None else np.full((len(g.v), 3), np.nan))
        if any(has_d):
            ds.append(g.duv if g.duv is not None else np.zeros((len(g.v), 2)))
        off += len(g.v)
    return Geo(np.vstack(vs), fs, ms, np.vstack(ns) if ns else None, np.vstack(ds) if ds else None)


def from_bm(bm, matkey='dark_grey'):
    bm.verts.ensure_lookup_table(); bm.verts.index_update()
    v = np.array([vv.co[:] for vv in bm.verts]).reshape(-1, 3)
    f = [tuple(vv.index for vv in ff.verts) for ff in bm.faces]
    return Geo(v, f, [matkey] * len(f))


def to_bm(g):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in g.v]
    for p in g.f:
        try:
            bm.faces.new([vs[i] for i in p])
        except ValueError:
            pass
    return bm


# --------------------------------------------------------------------------- primitives
def box(x0, x1, y0, y1, z0, z1, m='dark_grey'):
    xs = sorted((x0, x1)); ys = sorted((y0, y1)); zs = sorted((z0, z1))
    v = [(xs[i], ys[j], zs[k]) for k in (0, 1) for j in (0, 1) for i in (0, 1)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return Geo(v, f, [m] * 6)


def cbox(cx, cy, cz, sx, sy, sz, m='dark_grey'):
    return box(cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, cz - sz / 2, cz + sz / 2, m)


def _frame(axis):
    """Rotation matrix taking local +Z to `axis` ('x','y','z' or a vector)."""
    if isinstance(axis, str):
        axis = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1), '-x': (-1, 0, 0), '-y': (0, -1, 0), '-z': (0, 0, -1)}[axis]
    a = Vector(axis).normalized()
    q = Vector((0, 0, 1)).rotation_difference(a)
    return np.array(q.to_matrix())


def lathe(profile, segs=24, axis='z', origin=(0, 0, 0), m='dark_grey', close=False, arc=360.0, start=0.0):
    """Revolve profile [(r, h), ...] about local Z (r>=0). Points with r==0 become poles.
    Winding: outward normals when the profile runs with h increasing on the outside (CCW seen with r right, h up reversed) -
    use recalc on emit for closed shapes."""
    prof = [(float(r), float(h)) for r, h in profile]
    if close:
        prof = prof + [prof[0]]
    full = abs(arc - 360.0) < 1e-6
    n = segs if full else segs + 1
    ang = np.radians(start + np.arange(n) * (arc / segs))
    v = []; idx = []
    for r, h in prof:
        if r < 1e-9:
            idx.append([len(v)] * n)
            v.append((0.0, 0.0, h))
        else:
            row = []
            for a in ang:
                row.append(len(v)); v.append((r * math.cos(a), r * math.sin(a), h))
            idx.append(row)
    f = []
    ns = segs
    for i in range(len(prof) - 1):
        a = idx[i]; b = idx[i + 1]
        for j in range(ns):
            j2 = (j + 1) % n
            q = [a[j], a[j2], b[j2], b[j]]
            q2 = []
            for t in q:
                if t not in q2:
                    q2.append(t)
            if len(q2) >= 3:
                f.append(tuple(q2))
    g = Geo(v, f, [m] * len(f))
    R = np.eye(4); R[:3, :3] = _frame(axis); R[:3, 3] = origin
    return g.xf(R)


def cyl(r, h, segs=24, axis='z', origin=(0, 0, 0), m='dark_grey', cap=True, bevel=0.0, r2=None):
    """Cylinder from local z=0..h along axis."""
    r2 = r if r2 is None else r2
    p = []
    if cap:
        p.append((0, 0))
    if bevel > 0:
        p += [(r - bevel, 0), (r, bevel), (r2, h - bevel), (r2 - bevel, h)]
    else:
        p += [(r, 0), (r2, h)]
    if cap:
        p.append((0, h))
    g = lathe(p, segs, axis, origin, m)
    return g


def tube(path, r, segs=10, m='dark_grey', cap=True, closed=False):
    """Circular tube along a polyline (parallel-transport frames)."""
    P = [Vector(p) for p in path]
    n = len(P)
    rs = [r] * n if np.isscalar(r) else list(r)
    T = []
    for i in range(n):
        if closed:
            t = (P[(i + 1) % n] - P[i - 1])
        elif i == 0:
            t = P[1] - P[0]
        elif i == n - 1:
            t = P[-1] - P[-2]
        else:
            t = (P[i + 1] - P[i]).normalized() + (P[i] - P[i - 1]).normalized()
        T.append(t.normalized())
    up = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    u = T[0].cross(up).normalized()
    v = []; rows = []
    for i in range(n):
        if i > 0:
            q = T[i - 1].rotation_difference(T[i])
            u = (q @ u).normalized()
        w = T[i].cross(u).normalized()
        # mitre scale for sharp bends
        row = []
        for j in range(segs):
            a = 2 * math.pi * j / segs
            p = P[i] + (u * math.cos(a) + w * math.sin(a)) * rs[i]
            row.append(len(v)); v.append(p[:])
        rows.append(row)
    f = []
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        a = rows[i]; b = rows[(i + 1) % n]
        for j in range(segs):
            j2 = (j + 1) % segs
            f.append((a[j], a[j2], b[j2], b[j]))
    if cap and not closed:
        f.append(tuple(rows[0][::-1])); f.append(tuple(rows[-1]))
    return Geo(v, f, [m] * len(f))


def arc_pts(c, r, a0, a1, n, plane='xz'):
    """Points on an arc; plane gives which two axes the angle sweeps in."""
    out = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        p = list(c)
        ax = {'x': 0, 'y': 1, 'z': 2}
        p[ax[plane[0]]] += r * math.cos(a); p[ax[plane[1]]] += r * math.sin(a)
        out.append(tuple(p))
    return out


def fillet_path(pts, r, n=5):
    """Round the interior corners of a 3D polyline with radius r."""
    P = np.asarray(pts, dtype=np.float64)
    out = [P[0]]
    for i in range(1, len(P) - 1):
        a = P[i - 1]; b = P[i]; c = P[i + 1]
        d1 = a - b; d2 = c - b
        l1 = np.linalg.norm(d1); l2 = np.linalg.norm(d2)
        d1 = d1 / l1; d2 = d2 / l2
        ang = math.acos(max(-1.0, min(1.0, float(d1 @ d2))))
        if ang > math.pi - 1e-3 or ang < 1e-3:
            out.append(b); continue
        t = min(r / math.tan(ang / 2), l1 * 0.45, l2 * 0.45)
        rr = t * math.tan(ang / 2)
        p1 = b + d1 * t; p2 = b + d2 * t
        bis = (d1 + d2); bis = bis / np.linalg.norm(bis)
        cen = b + bis * (rr / math.sin(ang / 2))
        v1 = (p1 - cen) / rr; v2 = (p2 - cen) / rr
        om = math.acos(max(-1.0, min(1.0, float(v1 @ v2))))
        for k in range(n + 1):
            tt = k / n
            if om < 1e-6:
                v = v1
            else:
                v = (math.sin((1 - tt) * om) * v1 + math.sin(tt * om) * v2) / math.sin(om)
            out.append(cen + v * rr)
    out.append(P[-1])
    return [tuple(p) for p in out]


def rrect(w, h, r, n=4, cx=0.0, cy=0.0):
    """Rounded rectangle polygon (CCW), centre cx,cy."""
    r = min(r, w / 2 - 1e-6, h / 2 - 1e-6)
    pts = []
    for (sx, sy, a0) in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        ox = cx + sx * (w / 2 - r); oy = cy + sy * (h / 2 - r)
        for k in range(n + 1):
            a = math.radians(a0 + 90.0 * k / n)
            pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return pts


def arc2(c, r, a0, a1, n):
    return [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def rpoly(pts, r, n=4):
    """Round the corners of a closed 2D polygon with radius r (per-corner radius if list)."""
    P = np.asarray(pts, dtype=np.float64)
    m = len(P)
    out = []
    for i in range(m):
        a = P[i - 1]; b = P[i]; c = P[(i + 1) % m]
        rr = r[i] if isinstance(r, (list, tuple)) else r
        d1 = a - b; d2 = c - b
        l1 = np.linalg.norm(d1); l2 = np.linalg.norm(d2)
        d1 /= l1; d2 /= l2
        ang = math.acos(max(-1.0, min(1.0, float(d1 @ d2))))
        if rr <= 0 or ang > math.pi - 1e-3:
            out.append(b); continue
        t = min(rr / math.tan(ang / 2), l1 * 0.48, l2 * 0.48)
        r2 = t * math.tan(ang / 2)
        p1 = b + d1 * t; p2 = b + d2 * t
        cen = b + (d1 + d2) / np.linalg.norm(d1 + d2) * (r2 / math.sin(ang / 2))
        v1 = p1 - cen; v2 = p2 - cen
        a1 = math.atan2(v1[1], v1[0]); a2 = math.atan2(v2[1], v2[0])
        da = a2 - a1
        while da > math.pi: da -= 2 * math.pi
        while da < -math.pi: da += 2 * math.pi
        for k in range(n + 1):
            aa = a1 + da * k / n
            out.append(cen + r2 * np.array([math.cos(aa), math.sin(aa)]))
    return np.array(out)



def poly_area(p):
    p = np.asarray(p)
    x = p[:, 0]; y = p[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def offset_poly(pts, d):
    """Offset a closed 2D polygon by d (positive = outward for CCW polygons). Simple mitre offset."""
    p = np.asarray(pts, dtype=np.float64)
    if poly_area(p) < 0:
        d = -d
    e = np.roll(p, -1, axis=0) - p
    e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-12)
    nrm = np.stack([e[:, 1], -e[:, 0]], axis=1)       # outward normal of edge i (CCW)
    n_prev = np.roll(nrm, 1, axis=0)
    b = nrm + n_prev
    bl = np.linalg.norm(b, axis=1, keepdims=True)
    b = b / np.maximum(bl, 1e-9)
    cosh = np.clip(np.sum(b * nrm, axis=1, keepdims=True), 0.35, 1.0)
    return p + b * (d / cosh)


def resample_closed(pts, maxlen):
    p = np.asarray(pts, dtype=np.float64)
    out = []
    n = len(p)
    for i in range(n):
        a = p[i]; b = p[(i + 1) % n]
        k = max(1, int(math.ceil(np.linalg.norm(b - a) / maxlen)))
        for j in range(k):
            out.append(a + (b - a) * (j / k))
    return np.array(out)


def resample_open(pts, maxlen):
    p = np.asarray(pts, dtype=np.float64)
    out = []
    for i in range(len(p) - 1):
        a = p[i]; b = p[i + 1]
        k = max(1, int(math.ceil(np.linalg.norm(b - a) / maxlen)))
        for j in range(k):
            out.append(a + (b - a) * (j / k))
    out.append(p[-1])
    return np.array(out)


def split_poly_at(poly, vals, axis):
    """Insert vertices where closed polygon edges cross the given coordinate values (keeps CDT rows aligned)."""
    p = np.asarray(poly, dtype=np.float64)
    out = []
    n = len(p)
    for i in range(n):
        a = p[i]; b = p[(i + 1) % n]
        out.append(a)
        lo, hi = min(a[axis], b[axis]), max(a[axis], b[axis])
        ts = []
        for val in vals:
            if lo + 1e-7 < val < hi - 1e-7:
                ts.append((val - a[axis]) / (b[axis] - a[axis]))
        for t in sorted(ts):
            out.append(a + (b - a) * t)
    return np.array(out)


def spline(pts, n=8, closed=False):
    """Catmull-Rom through 2D/3D points -> dense polyline."""
    p = np.asarray(pts, dtype=np.float64)
    m = len(p)
    out = []
    rng = range(m) if closed else range(m - 1)
    for i in rng:
        if closed:
            p0, p1, p2, p3 = p[(i - 1) % m], p[i], p[(i + 1) % m], p[(i + 2) % m]
        else:
            p0 = p[max(i - 1, 0)]; p1 = p[i]; p2 = p[i + 1]; p3 = p[min(i + 2, m - 1)]
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    if not closed:
        out.append(p[-1])
    return np.array(out)


def pts_in_poly(pts, poly):
    """Even-odd point in polygon, vectorised. pts (N,2), poly (M,2)."""
    pts = np.asarray(pts); poly = np.asarray(poly)
    x = pts[:, 0][:, None]; y = pts[:, 1][:, None]
    x0 = poly[:, 0][None, :]; y0 = poly[:, 1][None, :]
    x1 = np.roll(poly[:, 0], -1)[None, :]; y1 = np.roll(poly[:, 1], -1)[None, :]
    cond = (y0 > y) != (y1 > y)
    with np.errstate(divide='ignore', invalid='ignore'):
        xi = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
    return (np.sum(cond & (x < xi), axis=1) % 2) == 1


def cdt(outer, holes=(), extra_pts=None, extra_lines=()):
    """Constrained Delaunay triangulation of a polygon with holes.
    Returns (points (N,2), tris (T,3)) for triangles inside outer and outside holes."""
    pts = []; edges = []

    def add_loop(loop):
        o = len(pts)
        n = len(loop)
        pts.extend([Vector((float(a), float(b))) for a, b in loop])
        edges.extend([(o + i, o + (i + 1) % n) for i in range(n)])
    add_loop(outer)
    for h in holes:
        add_loop(h)
    for ln in extra_lines:
        o = len(pts)
        pts.extend([Vector((float(a), float(b))) for a, b in ln])
        edges.extend([(o + i, o + i + 1) for i in range(len(ln) - 1)])
    if extra_pts is not None and len(extra_pts):
        ep = np.asarray(extra_pts)
        keep = pts_in_poly(ep, outer)
        for h in holes:
            keep &= ~pts_in_poly(ep, h)
        pts.extend([Vector((float(a), float(b))) for a, b in ep[keep]])
    res = geometry.delaunay_2d_cdt(pts, edges, [], 0, 1e-7, False)
    pv = np.array([p[:] for p in res[0]]).reshape(-1, 2)
    tris = np.array([t for t in res[2] if len(t) == 3], dtype=np.int64).reshape(-1, 3)
    cen = pv[tris].mean(axis=1)
    keep = pts_in_poly(cen, outer)
    for h in holes:
        keep &= ~pts_in_poly(cen, h)
    tris = tris[keep]
    # make CCW
    a = pv[tris[:, 0]]; b = pv[tris[:, 1]]; c = pv[tris[:, 2]]
    cr = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    tris[cr < 0] = tris[cr < 0][:, ::-1]
    tris = tris[np.abs(cr) > 1e-12]
    return pv, tris


def _match_idx(pv, loop):
    d = np.linalg.norm(pv[None, :, :] - np.asarray(loop)[:, None, :], axis=2)
    return np.argmin(d, axis=1)


def prism(poly, z0, z1, m='dark_grey', holes=(), plane='xy', cap0=True, cap1=True):
    """Extrude a 2D polygon (with holes). plane 'xy' -> along z, 'xz' -> along y, 'yz' -> along x."""
    outer = np.asarray(poly, dtype=np.float64)
    if poly_area(outer) < 0:
        outer = outer[::-1]
    hs = []
    for h in holes:
        h = np.asarray(h, dtype=np.float64)
        if poly_area(h) < 0:
            h = h[::-1]
        hs.append(h)
    pv, tris = cdt(outer, hs)
    n = len(pv)
    lo = min(z0, z1); hi = max(z0, z1)
    v = np.vstack([np.column_stack([pv, np.full(n, lo)]), np.column_stack([pv, np.full(n, hi)])])
    f = []
    if cap0:
        f += [tuple(int(i) for i in t[::-1]) for t in tris]
    if cap1:
        f += [tuple(int(i) + n for i in t) for t in tris]
    io = _match_idx(pv, outer)
    k = len(io)
    for i in range(k):
        a = int(io[i]); b = int(io[(i + 1) % k])
        f.append((a, b, b + n, a + n))
    for h in hs:
        ih = _match_idx(pv, h)
        k = len(ih)
        for i in range(k):
            a = int(ih[i]); b = int(ih[(i + 1) % k])
            f.append((b, a, a + n, b + n))
    g = Geo(v, f, [m] * len(f))
    if plane == 'xz':     # (u,v,w) -> (u, w, v): extrude along Y ; keep handedness by flipping
        g.v = g.v[:, [0, 2, 1]]; g.f = [p[::-1] for p in g.f]
    elif plane == 'yz':   # (u,v,w) -> (w, u, v)
        g.v = g.v[:, [2, 0, 1]]
    return g


def sweep(profile, path, m='dark_grey', closed_profile=True, cap=True, up=(0, 0, 1), closed_path=False, scales=None):
    """Sweep a 2D profile (local x = 'side' axis, y = 'up' axis) along a 3D path. Frames keep `up` fixed."""
    P = [Vector(p) for p in path]
    n = len(P)
    upv = Vector(up)
    prof = np.asarray(profile, dtype=np.float64)
    k = len(prof)
    v = []; rows = []
    for i in range(n):
        if closed_path:
            t = P[(i + 1) % n] - P[i - 1]
        elif i == 0:
            t = P[1] - P[0]
        elif i == n - 1:
            t = P[-1] - P[-2]
        else:
            t = (P[i + 1] - P[i]).normalized() + (P[i] - P[i - 1]).normalized()
        t.normalize()
        side = t.cross(upv)
        if side.length < 1e-6:
            side = Vector((1, 0, 0))
        side.normalize()
        u2 = side.cross(t).normalized()
        # mitre compensation
        sc = 1.0
        if 0 < i < n - 1 or closed_path:
            a = (P[i] - P[i - 1]).normalized(); b = (P[(i + 1) % n] - P[i]).normalized()
            c = max(0.3, math.sqrt(max(0.0, (1 + a.dot(b)) / 2)))
            sc = 1.0 / c
        s2 = 1.0 if scales is None else scales[i]
        row = []
        for (px, py) in prof:
            p = P[i] + side * (px * sc * s2) + u2 * (py * s2)
            row.append(len(v)); v.append(p[:])
        rows.append(row)
    f = []
    kk = k if closed_profile else k - 1
    rng = range(n) if closed_path else range(n - 1)
    for i in rng:
        a = rows[i]; b = rows[(i + 1) % n]
        for j in range(kk):
            j2 = (j + 1) % k
            f.append((a[j], b[j], b[j2], a[j2]))
    if cap and closed_profile and not closed_path:
        f.append(tuple(rows[0])); f.append(tuple(rows[-1][::-1]))
    return Geo(v, f, [m] * len(f))


def grid(fn, us, vs, m='paint', normals=True, flip=False, wrap_u=False):
    """Structured surface P = fn(U, V) (vectorised: arrays in, (..,3) out). Custom normals from finite differences."""
    us = np.asarray(us, dtype=np.float64); vs = np.asarray(vs, dtype=np.float64)
    U, V = np.meshgrid(us, vs, indexing='ij')
    P = fn(U, V)
    nu, nv = len(us), len(vs)
    v = P.reshape(-1, 3)
    f = []
    ru = nu if wrap_u else nu - 1
    for i in range(ru):
        i2 = (i + 1) % nu
        for j in range(nv - 1):
            a = i * nv + j; b = i2 * nv + j; c = i2 * nv + j + 1; d = i * nv + j + 1
            f.append((a, d, c, b) if flip else (a, b, c, d))
    g = Geo(v, f, [m] * len(f))
    if normals:
        g.vn = surf_normals(fn, U.ravel(), V.ravel(), flip=flip)
    return g


def surf_normals(fn, u, v, eps=1e-4, flip=False):
    du = fn(u + eps, v) - fn(u - eps, v)
    dv = fn(u, v + eps) - fn(u, v - eps)
    n = np.cross(du, dv)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return -n if flip else n


def panel(fn, outer, holes=(), grid_u=None, grid_v=None, m='paint', flip=False, fillet=0.003, flange=0.012,
          extra_lines=(), offset=0.0, flange_m=None, maxseg=None, edge_fillet_holes=True, snap_u=None, snap_v=None, outer_flange=True, uvp=False):
    """Trimmed patch of the parametric surface fn(u,v)->xyz.
    outer / holes: closed polygons in (u,v). Interior Steiner points on the grid grid_u x grid_v.
    The patch gets a small rolled edge (fillet) and a return flange going inwards along -normal.
    flip=True reverses the surface orientation (normal = -(du x dv))."""
    outer = np.asarray(outer, dtype=np.float64)
    if poly_area(outer) < 0:
        outer = outer[::-1]
    hs = []
    for h in holes:
        h = np.asarray(h, dtype=np.float64)
        if poly_area(h) < 0:
            h = h[::-1]
        hs.append(h)
    if maxseg:
        outer = resample_closed(outer, maxseg)
        hs = [resample_closed(h, maxseg) for h in hs]
    if snap_u is not None:
        outer = split_poly_at(outer, snap_u, 0); hs = [split_poly_at(h, snap_u, 0) for h in hs]
    if snap_v is not None:
        outer = split_poly_at(outer, snap_v, 1); hs = [split_poly_at(h, snap_v, 1) for h in hs]
    gp = None
    if grid_u is not None and grid_v is not None:
        GU, GV = np.meshgrid(grid_u, grid_v, indexing='ij')
        gp = np.column_stack([GU.ravel(), GV.ravel()])
        # drop grid points that are too close to a boundary (avoid slivers)
        allb = np.vstack([outer] + hs)
        d = np.min(np.linalg.norm(gp[:, None, :] - allb[None, :, :], axis=2), axis=1)
        gp = gp[d > 0.012]
    pv, tris = cdt(outer, hs, gp, extra_lines)

    def P(uv):
        return fn(uv[:, 0], uv[:, 1])

    def N(uv):
        return surf_normals(fn, uv[:, 0], uv[:, 1], flip=flip)
    v3 = P(pv); n3 = N(pv)
    if offset:
        v3 = v3 + n3 * offset
    f = [tuple(int(i) for i in (t[::-1] if flip else t)) for t in tris]
    mats = [m] * len(f)
    verts = [v3]; norms = [n3]; duvs = [pv.copy()]
    base = len(pv)
    fm = flange_m or m

    def edge_strip(loop, is_hole):
        nonlocal base
        idx = _match_idx(pv, loop)
        k = len(loop)
        p = v3[idx]; nn = n3[idx]
        # in-surface outward direction (away from the panel material)
        tng = np.roll(p, -1, axis=0) - np.roll(p, 1, axis=0)
        tng /= np.maximum(np.linalg.norm(tng, axis=1, keepdims=True), 1e-12)
        out = np.cross(tng, nn)
        # orientation: for CCW outer loop in (u,v) with normal du x dv, cross(t, n) points outward.
        if flip:
            out = -out
        if is_hole:
            pass  # hole loops are CCW too after normalisation -> reverse sign
        sgn = -1.0 if is_hole else 1.0
        out = out * sgn
        out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)
        r1 = p + out * fillet - nn * fillet          # end of the rolled edge
        n1 = out
        r2 = p + out * fillet - nn * flange
        verts.extend([r1, r2]); norms.extend([n1, n1]); duvs.extend([pv[idx], pv[idx]])
        i1 = base + np.arange(k); i2 = base + k + np.arange(k)
        base += 2 * k
        for i in range(k):
            j = (i + 1) % k
            a, b = int(idx[i]), int(idx[j])
            q1 = (a, b, int(i1[j]), int(i1[i])); q2 = (int(i1[i]), int(i1[j]), int(i2[j]), int(i2[i]))
            rev = (flip != is_hole)
            # outer loop CCW with normal up: quad (a, b, b1, a1) faces outward -> needs reversing
            if not rev:
                q1 = q1[::-1]; q2 = q2[::-1]
            f.append(q1); mats.append(m)
            f.append(q2); mats.append(fm)
    if flange > 0:
        if outer_flange:
            edge_strip(outer, False)
        if edge_fillet_holes:
            for h in hs:
                edge_strip(h, True)
    g = Geo(np.vstack(verts), f, mats, np.vstack(norms), duv=np.vstack(duvs) if uvp else None)
    return g


# --------------------------------------------------------------------------- emitting Blender objects
OBJS = []
_cnt = [0]


def emit(g, name, grp='Details', td=1.0, sharp=40.0, recalc=None, bevel=0.0, bevel_seg=1, wn=False, smooth=True,
         merge=1e-5, col=None, dice=1.0):
    """Create a Blender object from a Geo. grp: Body/Details/Details2/Glass/Steering/WheelF/WheelR."""
    if g is None or not len(g.f):
        return None
    if recalc and g.vn is not None:
        g = g.copy(); g.vn = None
    _cnt[0] += 1
    me = bpy.data.meshes.new(name)
    keys = []
    for k in g.m:
        if k not in keys:
            keys.append(k)
    midx = {k: i for i, k in enumerate(keys)}
    me.from_pydata(g.v.tolist(), [], g.f)
    for k in keys:
        me.materials.append(mat(k) if isinstance(k, str) else k)
    me.polygons.foreach_set('material_index', [midx[k] for k in g.m])
    me.update()
    custom = g.vn is not None
    if g.duv is not None:
        uvl = me.uv_layers.new(name='decal')
        li = np.zeros(len(me.loops), dtype=np.int32); me.loops.foreach_get('vertex_index', li)
        uvl.data.foreach_set('uv', g.duv[li].ravel())
    if recalc is None:
        recalc = not custom
    if recalc or merge or not custom:
        bm = bmesh.new(); bm.from_mesh(me)
        if merge and not custom:
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge)
        if not custom and dice:
            # cut long faces so that UV islands can be split into tiles of about 1 m (dense atlas packing)
            lo = g.v.min(axis=0); hi = g.v.max(axis=0)
            for ax in range(3):
                if hi[ax] - lo[ax] < 1.3:
                    continue
                el = max((e.calc_length() for e in bm.edges), default=0.0)
                if el < 1.05:
                    break
                for c in np.arange(lo[ax] + dice, hi[ax] - 0.05, dice):
                    no = [0.0, 0.0, 0.0]; no[ax] = 1.0
                    co = [0.0, 0.0, 0.0]; co[ax] = float(c)
                    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
                    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=co, plane_no=no)
        if recalc:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free()
    me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if custom:
        vn = g.vn.copy()
        bad = ~np.isfinite(vn).all(axis=1)
        if bad.any():
            me.update()
            auto = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('normal', auto)
            vn[bad] = auto.reshape(-1, 3)[bad]
        me.normals_split_custom_set_from_vertices(vn.tolist())
    else:
        if smooth and sharp is not None:
            me.set_sharp_from_angle(angle=math.radians(sharp))
        if bevel > 0 or wn:
            if bevel > 0:
                md = ob.modifiers.new('bev', 'BEVEL')
                md.width = bevel; md.segments = bevel_seg; md.limit_method = 'ANGLE'
                md.angle_limit = math.radians(sharp if sharp else 40.0)
                md.harden_normals = True; md.miter_outer = 'MITER_ARC'
            if wn:
                md2 = ob.modifiers.new('wn', 'WEIGHTED_NORMAL'); md2.keep_sharp = True; md2.weight = 60
            dg = bpy.context.evaluated_depsgraph_get()
            me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            ob.modifiers.clear()
            ob.data = me2
            bpy.data.meshes.remove(me)
            me = me2
    ob['grp'] = grp
    ob['td'] = float(td)
    OBJS.append(ob)
    return ob


def emit_lr(g, name, grp='Details', **kw):
    """Emit a part and its mirror image (linked duplicate with x scale -1: shares mesh and UVs)."""
    a = emit(g, name + '_L', grp, **kw)
    if a is None:
        return None, None
    b = dup(a, Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0)), name + '_R')
    return a, b


def dup(ob, M, name=None):
    o = ob.copy()
    o.name = name or ob.name + '_i'
    o.matrix_world = Matrix(M) @ ob.matrix_world
    bpy.context.scene.collection.objects.link(o)
    o['grp'] = ob['grp']; o['td'] = ob['td']
    OBJS.append(o)
    return o


def T(x=0.0, y=0.0, z=0.0):
    return Matrix.Translation((x, y, z))


def R(axis, deg):
    return Matrix.Rotation(math.radians(deg), 4, axis)


def tri_count(objs=None):
    tot = {}
    for o in (objs or OBJS):
        if o.type != 'MESH':
            continue
        me = o.data
        n = sum(len(p.vertices) - 2 for p in me.polygons)
        tot[o['grp']] = tot.get(o['grp'], 0) + n
    return tot


# --------------------------------------------------------------------------- surface helpers
def on_surf(fn, u, v, d=0.0, flip=False):
    """Point(s) on a parametric surface pushed outward by d along the normal."""
    u = np.atleast_1d(np.asarray(u, dtype=np.float64)); v = np.atleast_1d(np.asarray(v, dtype=np.float64))
    u, v = np.broadcast_arrays(u, v)
    p = fn(u, v)
    n = surf_normals(fn, u.ravel(), v.ravel(), flip=flip).reshape(p.shape)
    return p + n * d


def offset_fn(fn, d, flip=False):
    """Surface fn pushed along its normal by d (vectorised)."""
    def g(u, v):
        u = np.asarray(u, dtype=np.float64); v = np.asarray(v, dtype=np.float64)
        u, v = np.broadcast_arrays(u, v)
        sh = u.shape
        p = fn(u.ravel(), v.ravel())
        n = surf_normals(fn, u.ravel(), v.ravel(), flip=flip)
        return (p + n * d).reshape(sh + (3,))
    return g


def _match(pv, loop):
    d = np.linalg.norm(pv[None, :, :] - np.asarray(loop)[:, None, :], axis=2)
    return np.argmin(d, axis=1)


def slab(fn, pts2d, d0, d1, m, flip=False, maxseg=0.05, holes=(), m_side=None):
    """Solid plate: 2D polygon (in surface parameter space) between normal offsets d0 < d1 (outer face at d1)."""
    poly = np.asarray(pts2d, dtype=np.float64)
    if poly_area(poly) < 0:
        poly = poly[::-1]
    poly = resample_closed(poly, maxseg)
    hs = []
    for h in holes:
        h = np.asarray(h, dtype=np.float64)
        if poly_area(h) < 0:
            h = h[::-1]
        hs.append(resample_closed(h, maxseg))
    pv, tris = cdt(poly, hs)
    a = on_surf(fn, pv[:, 0], pv[:, 1], d0, flip); b = on_surf(fn, pv[:, 0], pv[:, 1], d1, flip)
    n = len(pv)
    f = [tuple(int(i) for i in (t if flip else t[::-1])) for t in tris] + [tuple(int(i) + n for i in (t[::-1] if flip else t)) for t in tris]
    ms = [m] * len(f)
    ms_ = m_side or m
    for loop, rev in [(poly, False)] + [(h, True) for h in hs]:
        idx = _match(pv, loop)
        k = len(idx)
        for i in range(k):
            p = int(idx[i]); q = int(idx[(i + 1) % k])
            fc = (p, q, q + n, p + n) if not flip else (q, p, p + n, q + n)
            if rev:
                fc = fc[::-1]
            f.append(fc); ms.append(ms_)
    return Geo(np.vstack([a, b]), f, ms)


def frame_xf(origin, xaxis, yaxis):
    """4x4 matrix from an origin and two (orthonormalised) axes; z = x cross y."""
    o = np.asarray(origin, dtype=np.float64)
    x = np.asarray(xaxis, dtype=np.float64); x = x / np.linalg.norm(x)
    y = np.asarray(yaxis, dtype=np.float64); y = y - x * (x @ y); y = y / np.linalg.norm(y)
    z = np.cross(x, y)
    M = np.eye(4); M[:3, 0] = x; M[:3, 1] = y; M[:3, 2] = z; M[:3, 3] = o
    return M


def rbox(x0, x1, y0, y1, z0, z1, r, m='dark_grey', seg=2, axis='z'):
    """Box with rounded vertical edges (rounded rectangle prism along axis)."""
    if axis == 'z':
        p = rpoly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], r, seg)
        return prism(p, z0, z1, m)
    if axis == 'y':   # rounded in the xz plane, extruded along y
        p = rpoly([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], r, seg)
        return prism(p, y0, y1, m, plane='xz')
    p = rpoly([(y0, z0), (y1, z0), (y1, z1), (y0, z1)], r, seg)
    return prism(p, x0, x1, m, plane='yz')
