"""Join the source parts, unwrap, bake (Cycles CPU), build the final materials and export the GLB."""
import bpy, bmesh, math, os, time, numpy as np
from mathutils import Matrix, Vector
import lib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXOUT = os.path.join(ROOT, 'tmp', 'tex', 'out')
KEY = 'evbus'


def log(*a):
    print('[export]', *a, flush=True)


# ----------------------------------------------------------------------------- unwrap
def _decal_metric_uv(me, td):
    co = np.array([v.co[:] for v in me.vertices], dtype=np.float64)
    li = np.zeros(len(me.loops), dtype=np.int32); me.loops.foreach_get('vertex_index', li)
    d = np.zeros(len(me.loops) * 2); me.uv_layers['decal'].data.foreach_get('uv', d); d = d.reshape(-1, 2)
    ls = np.zeros(len(me.polygons), dtype=np.int32); me.polygons.foreach_get('loop_start', ls)
    lt = np.zeros(len(me.polygons), dtype=np.int32); me.polygons.foreach_get('loop_total', lt)
    A = []; b = []
    for a, n in zip(ls, lt):
        for k in range(n):
            i, j = a + k, a + (k + 1) % n
            du, dv = d[j] - d[i]
            A.append((du * du, dv * dv)); b.append(np.sum((co[li[j]] - co[li[i]]) ** 2))
    sq = np.linalg.lstsq(np.array(A), np.array(b), rcond=None)[0]
    sx, sy = np.sqrt(np.maximum(sq, 1e-12))
    return (d - d.min(axis=0)) * np.array([sx, sy]) * td


def _planar_uv(me, td):
    """Metric planar UVs for a flat mesh (None if it is not flat)."""
    co = np.array([v.co[:] for v in me.vertices], dtype=np.float64)
    p = me.polygons[0]
    vs = [co[i] for i in p.vertices]
    n = np.array(p.normal[:], dtype=np.float64)
    if np.linalg.norm(n) < 0.5 or np.abs((co - vs[0]) @ n).max() > 1e-3:
        return None
    ax = vs[1] - vs[0]; ax /= max(np.linalg.norm(ax), 1e-12)
    ay = np.cross(n, ax)
    li = np.zeros(len(me.loops), dtype=np.int32); me.loops.foreach_get('vertex_index', li)
    d = co[li] - vs[0]
    uv = np.column_stack([d @ ax, d @ ay])
    return (uv - uv.min(axis=0)) * td


def unwrap_unique(objs):
    """Give every unique mesh an atlas UV layer 'UVMap' in pseudo-metric units (metres * td)."""
    seen = {}
    vl = bpy.context.view_layer
    for o in objs:
        me = o.data
        if me.name in seen:
            continue
        seen[me.name] = True
        td = float(o.get('td', 1.0))
        if 'UVMap' in me.uv_layers:
            me.uv_layers.remove(me.uv_layers['UVMap'])
        uvl = me.uv_layers.new(name='UVMap')
        me.uv_layers.active = uvl
        uvl.active_render = True
        nl = len(me.loops)
        if o.get('sector'):
            sector_unwrap(o, int(o['sector']), td)
            continue
        if 'decal' in me.uv_layers and o.name.startswith('dest_') and o.name.endswith('_led'):
            # LED sign grids: their decal UVs, scaled to metres per axis (no distortion, one island)
            uv = _decal_metric_uv(me, td)
        elif len(me.polygons) <= 4 and _planar_uv(me, td) is not None:
            # small flat decals: smart_project can return a sliver for these; project on the face plane instead
            uv = _planar_uv(me, td)
        elif o.get('grp') == 'Body' and 'decal' in me.uv_layers:
            # painted body panels: their (u, z) perimeter parameters are already metric and distortion-free,
            # so use them directly (smart_project squashed the wrapped corners and smeared the livery)
            dv = np.zeros(nl * 2); me.uv_layers['decal'].data.foreach_get('uv', dv); dv = dv.reshape(-1, 2)
            from shell import TT as _TT
            ls_ = np.zeros(len(me.polygons), dtype=np.int32); me.polygons.foreach_get('loop_start', ls_)
            lt_ = np.zeros(len(me.polygons), dtype=np.int32); me.polygons.foreach_get('loop_total', lt_)
            for a_, n_ in zip(ls_, lt_):
                seg = dv[a_:a_ + n_, 0]
                if seg.max() - seg.min() > _TT / 2:      # face across the u wrap at the rear centre
                    seg[seg < 0] += _TT
            me.uv_layers['decal'].data.foreach_set('uv', dv.astype(np.float32).ravel())   # same colour (REPEAT), no smear
            uv = (dv - dv.min(axis=0)) * td
            uv = split_islands(me, uv, 1.5)
        elif 'uv_preset' in o:
            pv = np.array(o['uv_preset'], dtype=np.float64).reshape(-1, 2)
            li = np.zeros(nl, dtype=np.int32); me.loops.foreach_get('vertex_index', li)
            uv = pv[li] * td
        else:
            hid = o.hide_render, o.hide_viewport
            o.hide_viewport = False
            o.hide_set(False)
            for s in bpy.context.selected_objects:
                s.select_set(False)
            o.select_set(True); vl.objects.active = o
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            try:
                bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
            except Exception as e:
                log('smart_project failed', o.name, e)
            bpy.ops.object.mode_set(mode='OBJECT')
            o.select_set(False)
            uv = np.zeros(nl * 2); me.uv_layers['UVMap'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
            # scale to metric
            a3, a2 = mesh_areas(me, uv)
            k = math.sqrt(a3 / a2) if a2 > 1e-12 else 1.0
            uv = (uv - uv.min(axis=0)) * k * td
            uv = split_islands(me, uv, 1.0)
        me.uv_layers['UVMap'].data.foreach_set('uv', uv.astype(np.float32).ravel())
    return list(seen.keys())


def uv_islands(me, uv):
    """Loop-index arrays of the UV islands (loops connected through faces, or through a shared vertex with equal UV)."""
    nl = len(me.loops)
    li = np.zeros(nl, dtype=np.int32); me.loops.foreach_get('vertex_index', li)
    ls = np.zeros(len(me.polygons), dtype=np.int32); me.polygons.foreach_get('loop_start', ls)
    lt = np.zeros(len(me.polygons), dtype=np.int32); me.polygons.foreach_get('loop_total', lt)
    parent = np.arange(nl)

    def find(a):
        r = a
        while parent[r] != r:
            r = parent[r]
        while parent[a] != r:
            parent[a], a = r, parent[a]
        return r

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    for a, n in zip(ls, lt):
        for m in range(1, n):
            union(a, a + m)
    key = np.column_stack([li, np.round(uv * 1e5).astype(np.int64)])
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    first = {}
    for l, kk in enumerate(inv):
        if kk in first:
            union(first[kk], l)
        else:
            first[kk] = l
    roots = np.array([find(i) for i in range(nl)])
    return roots, ls, lt


def split_islands(me, uv, lmax):
    """Cut UV islands longer than lmax into tiles (by face centroid) and pull the tiles apart, so the packer can
    place them independently.  Geometry is untouched; only UV seams are added."""
    if len(uv) == 0:
        return uv
    roots, ls, lt = uv_islands(me, uv)
    uv = uv.copy()
    fid = np.repeat(np.arange(len(ls)), lt)
    nsplit = 0
    for r in np.unique(roots):
        sel = roots == r
        lo = uv[sel].min(axis=0); hi = uv[sel].max(axis=0)
        if (hi - lo).max() <= lmax * 1.15:
            continue
        faces = np.unique(fid[sel])
        for f in faces:
            a, n = ls[f], lt[f]
            c = uv[a:a + n].mean(axis=0)
            b = np.floor((c - lo) / lmax)
            uv[a:a + n] += b * lmax * 0.5
        nsplit += 1
    return uv


def sector_unwrap(o, nsec, td):
    """UVs for an n-fold rotationally symmetric mesh (axis = local Z): unwrap the faces of one sector and give the
    matching faces of every other sector the same UVs (they overlap in the atlas, so the texture is n times denser)."""
    from mathutils import kdtree
    me = o.data
    npoly = len(me.polygons); nl = len(me.loops)
    co = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    li = np.zeros(nl, dtype=np.int32); me.loops.foreach_get('vertex_index', li)
    ls = np.zeros(npoly, dtype=np.int32); me.polygons.foreach_get('loop_start', ls)
    lt = np.zeros(npoly, dtype=np.int32); me.polygons.foreach_get('loop_total', lt)
    cen = np.array([co[li[a:a + n]].mean(axis=0) for a, n in zip(ls, lt)])
    th = 2 * math.pi / nsec
    phi = np.mod(np.arctan2(cen[:, 1], cen[:, 0]), 2 * math.pi)
    k = np.floor(phi / th + 1e-9).astype(int) % nsec
    r = np.hypot(cen[:, 0], cen[:, 1])
    k[r < 1e-6] = 0
    sel0 = np.where(k == 0)[0]
    # temp object with the sector-0 faces
    bm = bmesh.new(); bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    keep = set(sel0.tolist())
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep], context='FACES')
    tme = bpy.data.meshes.new('tmp_sector'); bm.to_mesh(tme); bm.free()
    tob = bpy.data.objects.new('tmp_sector', tme); bpy.context.scene.collection.objects.link(tob)
    vl = bpy.context.view_layer
    for s_ in bpy.context.selected_objects:
        s_.select_set(False)
    tob.select_set(True); vl.objects.active = tob
    tme.uv_layers.new(name='UVMap')
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    tl = len(tme.loops)
    tuv = np.zeros(tl * 2); tme.uv_layers['UVMap'].data.foreach_get('uv', tuv); tuv = tuv.reshape(-1, 2)
    tco = np.zeros(len(tme.vertices) * 3); tme.vertices.foreach_get('co', tco); tco = tco.reshape(-1, 3)
    tli = np.zeros(tl, dtype=np.int32); tme.loops.foreach_get('vertex_index', tli)
    tls = np.zeros(len(tme.polygons), dtype=np.int32); tme.polygons.foreach_get('loop_start', tls)
    tlt = np.zeros(len(tme.polygons), dtype=np.int32); tme.polygons.foreach_get('loop_total', tlt)
    tcen = np.array([tco[tli[a:a + n]].mean(axis=0) for a, n in zip(tls, tlt)])
    kd = kdtree.KDTree(len(tcen))
    for i, c in enumerate(tcen):
        kd.insert(Vector(c), i)
    kd.balance()
    uv = np.zeros((nl, 2))
    worst = 0.0
    for f in range(npoly):
        a = -k[f] * th
        R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.0]])
        c = R @ cen[f]
        _, j, dist = kd.find(Vector(c))
        worst = max(worst, dist)
        pts = co[li[ls[f]:ls[f] + lt[f]]] @ R.T
        tp = tco[tli[tls[j]:tls[j] + tlt[j]]]
        for m in range(lt[f]):
            q = np.argmin(np.linalg.norm(tp - pts[m], axis=1))
            uv[ls[f] + m] = tuv[tls[j] + q]
    bpy.data.objects.remove(tob); bpy.data.meshes.remove(tme)
    a3, a2 = mesh_areas(me, uv)
    kk = math.sqrt(a3 / a2) if a2 > 1e-12 else 1.0
    uv = (uv - uv.min(axis=0)) * kk * td
    me.uv_layers['UVMap'].data.foreach_set('uv', uv.astype(np.float32).ravel())
    log(f'sector unwrap {o.name}: {npoly} faces, sector-0 {len(sel0)}, worst centroid match {worst * 1000:.2f} mm')


def mesh_areas(me, uv):
    """Total 3D area and UV area (fan triangulation)."""
    nl = len(me.loops)
    li = np.zeros(nl, dtype=np.int32); me.loops.foreach_get('vertex_index', li)
    co = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    ls = np.zeros(len(me.polygons), dtype=np.int32); me.polygons.foreach_get('loop_start', ls)
    lt = np.zeros(len(me.polygons), dtype=np.int32); me.polygons.foreach_get('loop_total', lt)
    a3 = 0.0; a2 = 0.0
    mx = int(lt.max()) if len(lt) else 0
    for k in range(1, mx - 1):
        sel = lt > k + 1
        i0 = ls[sel]; i1 = ls[sel] + k; i2 = ls[sel] + k + 1
        p0 = co[li[i0]]; p1 = co[li[i1]]; p2 = co[li[i2]]
        a3 += 0.5 * np.linalg.norm(np.cross(p1 - p0, p2 - p0), axis=1).sum()
        u0 = uv[i0]; u1 = uv[i1]; u2 = uv[i2]
        a2 += 0.5 * np.abs((u1[:, 0] - u0[:, 0]) * (u2[:, 1] - u0[:, 1]) - (u1[:, 1] - u0[:, 1]) * (u2[:, 0] - u0[:, 0])).sum()
    return a3, a2


# ----------------------------------------------------------------------------- numpy join
class Soup:
    """Triangle soup with per-corner normals / UVs, kept as numpy arrays."""
    def __init__(self):
        self.co = []; self.tri = []; self.nor = []; self.uv = []; self.duv = []; self.mat = []; self.tag = []
        self.mats = []       # material datablocks
        self.nv = 0
        self._cat = False

    def add(self, o, uv_offset=(0.0, 0.0), tag=0, M=None):
        me = o.data
        M = np.array(o.matrix_world if M is None else M)
        nvt = len(me.vertices); nl = len(me.loops); npoly = len(me.polygons)
        if npoly == 0:
            return
        co = np.zeros(nvt * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        co = co @ M[:3, :3].T + M[:3, 3]
        li = np.zeros(nl, dtype=np.int32); me.loops.foreach_get('vertex_index', li)
        mi = np.zeros(npoly, dtype=np.int32); me.polygons.foreach_get('material_index', mi)
        nor = np.zeros(nl * 3, dtype=np.float32); me.corner_normals.foreach_get('vector', nor); nor = nor.reshape(-1, 3).astype(np.float64)
        R = np.linalg.inv(M[:3, :3]).T
        nor = nor @ R.T
        nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
        uv = np.zeros(nl * 2, dtype=np.float32)
        if 'UVMap' in me.uv_layers:
            me.uv_layers['UVMap'].data.foreach_get('uv', uv)
        uv = uv.reshape(-1, 2).astype(np.float64) + np.array(uv_offset)
        duv = np.zeros(nl * 2, dtype=np.float32)
        if 'decal' in me.uv_layers:
            me.uv_layers['decal'].data.foreach_get('uv', duv)
        duv = duv.reshape(-1, 2).astype(np.float64)
        me.calc_loop_triangles()
        nt = len(me.loop_triangles)
        tl = np.zeros(nt * 3, dtype=np.int32); me.loop_triangles.foreach_get('loops', tl); tl = tl.reshape(-1, 3)
        tp = np.zeros(nt, dtype=np.int32); me.loop_triangles.foreach_get('polygon_index', tp)
        if np.linalg.det(M[:3, :3]) < 0:
            tl = tl[:, ::-1]
        slot = []
        for m in me.materials:
            if m not in self.mats:
                self.mats.append(m)
            slot.append(self.mats.index(m))
        slot = np.array(slot if slot else [0])
        self.tri.append(li[tl] + self.nv)
        self.nor.append(nor[tl]); self.uv.append(uv[tl]); self.duv.append(duv[tl])
        self.mat.append(slot[np.minimum(mi[tp], len(slot) - 1)]); self.tag.append(np.full(nt, tag, dtype=np.int32))
        self.co.append(co)
        self.nv += nvt

    def cat(self):
        if not self._cat:
            self.co = np.vstack(self.co); self.tri = np.vstack(self.tri); self.nor = np.vstack(self.nor)
            self.uv = np.vstack(self.uv); self.duv = np.vstack(self.duv)
            self.mat = np.concatenate(self.mat); self.tag = np.concatenate(self.tag)
            self._cat = True
        return self

    def build(self, name, sel=None, inv=None):
        """Create a Blender mesh object from (a subset of) the soup. sel: boolean mask over triangles."""
        self.cat()
        co = self.co
        if sel is None:
            sel = np.ones(len(self.tri), dtype=bool)
        sel = sel & (self.tri[:, 0] != self.tri[:, 1]) & (self.tri[:, 1] != self.tri[:, 2]) & (self.tri[:, 0] != self.tri[:, 2])
        # zero-area triangles and exact duplicates (same three vertices) make Mesh.validate() fail
        p = co[self.tri]
        area = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
        sel = sel & (area > 1e-12)
        srt = np.sort(self.tri, axis=1)
        _, first = np.unique(srt, axis=0, return_index=True)
        uniq = np.zeros(len(self.tri), dtype=bool); uniq[first] = True
        ndup = int((sel & ~uniq).sum()); nzero = int((~(area > 1e-12)).sum())
        sel = sel & uniq
        if ndup or nzero:
            log(f'  {name}: dropped {ndup} duplicate and {nzero} zero-area triangles')
        tri = self.tri[sel]; nor = self.nor[sel].reshape(-1, 3); uv = self.uv[sel].reshape(-1, 2); duv = self.duv[sel].reshape(-1, 2)
        mat = self.mat[sel]
        if inv is not None:
            Mi = np.array(inv)
            co = co @ Mi[:3, :3].T + Mi[:3, 3]
            nor = nor @ np.linalg.inv(Mi[:3, :3])
            nor = nor / np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
        used, tri2 = np.unique(tri.ravel(), return_inverse=True)
        nt = len(tri)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(used)); me.loops.add(nt * 3); me.polygons.add(nt)
        me.vertices.foreach_set('co', co[used].astype(np.float32).ravel())
        me.loops.foreach_set('vertex_index', tri2.astype(np.int32))
        me.polygons.foreach_set('loop_start', np.arange(0, nt * 3, 3, dtype=np.int32))
        l1 = me.uv_layers.new(name='UVMap'); l1.data.foreach_set('uv', uv.astype(np.float32).ravel())
        l2 = me.uv_layers.new(name='decal'); l2.data.foreach_set('uv', duv.astype(np.float32).ravel())
        me.uv_layers.active = l1; l1.active_render = True
        ids = np.unique(mat)
        lut = np.zeros(max(len(self.mats), 1), dtype=np.int32)
        for k, i in enumerate(ids):
            me.materials.append(self.mats[int(i)]); lut[int(i)] = k
        me.polygons.foreach_set('material_index', lut[mat])
        me.polygons.foreach_set('use_smooth', np.ones(nt, dtype=bool))
        me.update(calc_edges=True)
        if me.validate(verbose=False):
            log(f'  {name}: Mesh.validate() changed the mesh (still invalid)')
            # validate may drop faces: rebuild per-loop arrays would be needed -> report loudly
        me.normals_split_custom_set(nor.astype(np.float32).tolist()) if len(me.loops) == len(nor) else log('  normals skipped, loop count changed')
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def layout_offsets(objs):
    """Offsets that move every unique mesh's UVs to its own spot (so unrelated islands never overlap before packing)."""
    off = {}
    x = 0.0; y = 0.0; rowh = 0.0
    for o in objs:
        me = o.data
        if me.name in off:
            continue
        nl = len(me.loops)
        uv = np.zeros(nl * 2, dtype=np.float32); me.uv_layers['UVMap'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
        if len(uv) == 0:
            off[me.name] = (0.0, 0.0); continue
        mn = uv.min(axis=0); mx = uv.max(axis=0)
        w, h = (mx - mn) + 0.05
        if x + w > 60.0:
            x = 0.0; y += rowh; rowh = 0.0
        off[me.name] = (x - float(mn[0]), y - float(mn[1]))
        x += float(w); rowh = max(rowh, float(h))
    return off


def pack(ob, margin, shape='AABB'):
    vl = bpy.context.view_layer
    for s in bpy.context.selected_objects:
        s.select_set(False)
    ob.select_set(True); vl.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    t = time.time()
    try:
        bpy.ops.uv.pack_islands(rotate=True, rotate_method='CARDINAL', scale=True, merge_overlap=True, margin_method='FRACTION', margin=margin, shape_method=shape)
    except TypeError:
        bpy.ops.uv.pack_islands(rotate=True, scale=True, merge_overlap=True, margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')
    me = ob.data
    uv = np.zeros(len(me.loops) * 2, dtype=np.float32); me.uv_layers['UVMap'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    log('packed', ob.name, f'{time.time() - t:.1f}s  uv range', uv.min(axis=0), uv.max(axis=0))
    return uv


# ----------------------------------------------------------------------------- baking
def bake_setup(samples):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.render.threads_mode = 'FIXED'; sc.render.threads = 2
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.render.bake.margin = 6
    sc.render.bake.use_clear = True
    sc.render.bake.use_selected_to_active = False
    try:
        sc.render.bake.margin_type = 'EXTEND'
    except Exception:
        pass
    if sc.world is None:
        sc.world = bpy.data.worlds.new('W')
    sc.world.light_settings.distance = 1.2
    sc.world.light_settings.ao_factor = 1.0


def set_mode(mats, mode, img):
    """Rewire source materials for a bake pass. mode: 'emit_base' | 'emit_rough' | 'emit_metal' | 'bsdf'."""
    for m in mats:
        nt = m.node_tree
        N = nt.nodes; L = nt.links
        out = next(n for n in N if n.type == 'OUTPUT_MATERIAL')
        bsdf = next(n for n in N if n.type == 'BSDF_PRINCIPLED')
        tn = N.get('bake_target')
        if tn is None:
            tn = N.new('ShaderNodeTexImage'); tn.name = 'bake_target'
        tn.image = img
        N.active = tn
        em = N.get('bake_emit')
        if em is None:
            em = N.new('ShaderNodeEmission'); em.name = 'bake_emit'
        for l in list(em.inputs['Color'].links):
            L.remove(l)
        if mode == 'bsdf':
            L.new(bsdf.outputs[0], out.inputs['Surface'])
            continue
        if mode == 'emit_base':
            src = bsdf.inputs['Base Color']
            if src.links:
                L.new(src.links[0].from_socket, em.inputs['Color'])
            else:
                em.inputs['Color'].default_value = src.default_value[:]
        elif mode in ('emit_rough', 'emit_metal'):
            src = bsdf.inputs['Roughness' if mode == 'emit_rough' else 'Metallic']
            if src.links:
                L.new(src.links[0].from_socket, em.inputs['Color'])
            else:
                v = src.default_value
                em.inputs['Color'].default_value = (v, v, v, 1)
        em.inputs['Strength'].default_value = 1.0
        L.new(em.outputs[0], out.inputs['Surface'])


def bake_pass(ob, mats, mode, size, colorspace='Non-Color', samples=1, name='bk'):
    img = bpy.data.images.new(name, size, size, alpha=False, float_buffer=False)
    img.colorspace_settings.name = colorspace
    sc = bpy.context.scene
    sc.cycles.samples = samples
    for s in bpy.context.selected_objects:
        s.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    t = time.time()
    if mode == 'ao':
        set_mode(mats, 'bsdf', img)
        bpy.ops.object.bake(type='AO', margin=6)
    elif mode == 'normal':
        set_mode(mats, 'bsdf', img)
        bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', margin=6)
    else:
        set_mode(mats, mode, img)
        bpy.ops.object.bake(type='EMIT', margin=6)
    px = np.empty(size * size * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(size, size, 4)[..., :3].copy()
    bpy.data.images.remove(img)
    log(f'  bake {ob.name} {mode}: {time.time() - t:.1f}s')
    return px


def lin2srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def save_img(arr, path, quality=92):
    from PIL import Image
    a = (np.clip(arr[::-1], 0, 1) * 255.0 + 0.5).astype(np.uint8)
    Image.fromarray(a, 'RGB').save(path, quality=quality)


def bake_group(ob, name, size, ao_samples, paint=False, quick=False):
    """Bake BaseColor / ORM / Normal for a joined object. Returns dict of file paths."""
    mats = [m for m in ob.data.materials if m is not None]
    os.makedirs(TEXOUT, exist_ok=True)
    if quick:
        base = bake_pass(ob, mats, 'emit_base', size, 'sRGB', 1)
        rough = bake_pass(ob, mats, 'emit_rough', size)
        metal = bake_pass(ob, mats, 'emit_metal', size)
        ao = np.ones_like(base); nrm = np.zeros_like(base); nrm[..., 0] = 0.5; nrm[..., 1] = 0.5; nrm[..., 2] = 1.0
    else:
        base = bake_pass(ob, mats, 'emit_base', size, 'sRGB', 1)
        rough = bake_pass(ob, mats, 'emit_rough', size)
        metal = bake_pass(ob, mats, 'emit_metal', size)
        nrm = bake_pass(ob, mats, 'normal', size, 'Non-Color', 2)
        ao = bake_pass(ob, mats, 'ao', size, 'Non-Color', ao_samples)
    # image pixels come back in the image's own colour space for byte images: sRGB image -> values are display-referred
    ao1 = np.clip(ao[..., 0], 0, 1)
    if paint:
        # printed livery (the game shows it as it is): baked colour darkened a little in the creases (AO), glossy wrap
        k = 0.80 + 0.20 * np.clip(ao1 * 1.15, 0, 1) ** 1.3
        lin = np.where(base <= 0.04045, base / 12.92, ((np.clip(base, 0, 1) + 0.055) / 1.055) ** 2.4)
        base = lin2srgb(lin * k[..., None])
        rough = np.clip(rough + 0.08 * (1 - ao1[..., None]) ** 2, 0, 1)
    orm = np.stack([np.clip(0.25 + 0.75 * ao1, 0, 1), rough[..., 1], metal[..., 2]], axis=-1)
    paths = {}
    for key, arr, q in (('BaseColor', base, 92), ('ORM', orm, 92), ('Normal', nrm, 94)):
        p = os.path.join(TEXOUT, f'{name}_{key}.jpg')
        save_img(arr, p, q)
        paths[key] = p
    return paths


def gltf_settings_group():
    g = bpy.data.node_groups.get('glTF Material Output')
    if g is None:
        g = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
        g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
        g.nodes.new('NodeGroupInput')
    return g


def final_material(name, paths, rough=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N['Principled BSDF']
    def tex(p, cs):
        t = N.new('ShaderNodeTexImage')
        im = bpy.data.images.load(p); im.colorspace_settings.name = cs
        im.name = os.path.splitext(os.path.basename(p))[0]
        t.image = im
        return t
    tb = tex(paths['BaseColor'], 'sRGB')
    L.new(tb.outputs['Color'], b.inputs['Base Color'])
    to = tex(paths['ORM'], 'Non-Color')
    sep = N.new('ShaderNodeSeparateColor')
    L.new(to.outputs['Color'], sep.inputs[0])
    L.new(sep.outputs[1], b.inputs['Roughness'])
    L.new(sep.outputs[2], b.inputs['Metallic'])
    grp = N.new('ShaderNodeGroup'); grp.node_tree = gltf_settings_group()
    L.new(sep.outputs[0], grp.inputs['Occlusion'])
    tn = tex(paths['Normal'], 'Non-Color')
    nm = N.new('ShaderNodeNormalMap')
    L.new(tn.outputs['Color'], nm.inputs['Color'])
    L.new(nm.outputs['Normal'], b.inputs['Normal'])
    m.use_backface_culling = False
    return m


def plain_material(name, rgb, metal, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    m.use_backface_culling = False
    return m


# ----------------------------------------------------------------------------- main
SIZES = {'Paint': 2048, 'Details': 2048, 'Details2': 2048, 'Wheels': 1024}


def run(size=2048, ao_samples=24, quick=False, out_path=None):
    t0 = time.time()
    sc = bpy.context.scene
    objs = [o for o in lib.OBJS if o.type == 'MESH']
    groups = {}
    for o in objs:
        groups.setdefault(o['grp'], []).append(o)
    # mirror faces are kept apart
    def is_mirror(o):
        return o.name.startswith('mirrorface_main') or o.name.startswith('mirrorface_interior')
    atlas_groups = {
        'Paint': [o for o in groups.get('Body', []) if not o.get('proto')],
        'Details': [o for o in groups.get('Details', []) + groups.get('Steering', []) if not o.get('proto') and not is_mirror(o)],
        'Details2': [o for o in groups.get('Details2', []) if not o.get('proto')],
        'Wheels': groups.get('WheelF', []) + groups.get('WheelR', []),
    }
    bake_setup(ao_samples)
    # hide preview-only things during bakes
    glass = [o for o in groups.get('Glass', [])]
    for o in glass:
        o.hide_render = True
    soups = {}
    joined = {}
    for gname, gobjs in atlas_groups.items():
        t = time.time()
        unwrap_unique(gobjs)
        off = layout_offsets(gobjs)
        sp = Soup()
        for o in gobjs:
            tag = 0
            M = None
            if o['grp'] == 'Steering':
                tag = 1
            if gname == 'Wheels':
                tag = 1 if o['grp'] == 'WheelR' else 0
                # bake the two wheels far away from the bus and from each other
                M = Matrix.Translation((60.0 + (4.0 if tag else 0.0), 0.0, 0.0))
            sp.add(o, off[o.data.name], tag, M)
        ob = sp.build('J_' + gname)
        log(f'{gname}: {len(gobjs)} objects, {len(sp.tri)} tris, joined in {time.time() - t:.1f}s')
        uv = pack(ob, 0.0020 if gname != 'Wheels' else 0.003, 'CONCAVE')
        # store packed uvs back into the soup (per loop, same order)
        sp.uv = uv.reshape(-1, 3, 2).astype(np.float64)
        soups[gname] = sp; joined[gname] = ob
    # texel density report
    for gname, ob in joined.items():
        a3, a2 = mesh_areas(ob.data, soups[gname].uv.reshape(-1, 2))
        gs = SIZES.get(gname, size) if size >= 2048 else min(size, SIZES.get(gname, size))
        log(f'{gname}: area {a3:.1f} m2 (unique), uv fill {a2 * 100:.0f}%, mean density {gs * math.sqrt(a2 / max(a3, 1e-9)):.0f} px/m')
    # bake each joined object; hide the source parts of the group being baked
    tex = {}
    for gname, ob in joined.items():
        for o in atlas_groups[gname]:
            o.hide_render = True
        if gname == 'Wheels':
            pass
        gsize = SIZES.get(gname, size) if size >= 2048 else min(size, SIZES.get(gname, size))
        tex[gname] = bake_group(ob, gname if gname != 'Paint' else 'Body', gsize, ao_samples, paint=(gname == 'Paint'), quick=quick)
        ob.hide_render = False
        log(f'{gname} baked, elapsed {time.time() - t0:.0f}s')
    # ------------------------------------------------------------------ final objects
    for o in list(lib.OBJS):
        o.hide_render = True
    m_paint = final_material('M_Paint', tex['Paint'])
    m_det = final_material('M_Details', tex['Details'])
    m_det2 = final_material('M_Details2', tex['Details2'])
    m_wh = final_material('M_Wheels', tex['Wheels'])
    m_mirror = plain_material('M_mirror', (0.9, 0.9, 0.9), 1.0, 0.05)
    root = bpy.data.objects.new('EVBus', None)
    sc.collection.objects.link(root)
    finals = []

    def finish(ob, name, mat):
        me = ob.data
        ob.name = name; me.name = name
        if 'decal' in me.uv_layers:
            me.uv_layers.remove(me.uv_layers['decal'])
        if mat is not None:
            me.materials.clear(); me.materials.append(mat)
            me.polygons.foreach_set('material_index', [0] * len(me.polygons))
        ob.parent = root
        finals.append(ob)
        return ob
    # Body
    for ob in joined.values():
        bpy.data.objects.remove(ob)
    body = finish(soups['Paint'].build('Body'), 'Body', m_paint)
    # Details = Details atlas (non-steering) + Details2 atlas + mirror faces, three material slots
    spd = soups['Details']
    sel_main = spd.tag == 0
    sel_steer = spd.tag == 1
    big = Soup()
    d1 = spd.build('tmpd1', sel_main); d2 = soups['Details2'].build('tmpd2')
    for ob_, m_ in ((d1, m_det), (d2, m_det2)):
        ob_.data.materials.clear(); ob_.data.materials.append(m_)
        ob_.data.polygons.foreach_set('material_index', [0] * len(ob_.data.polygons))
        big.add(ob_)
    for o in groups.get('Details', []):
        if is_mirror(o):
            me = o.data
            if 'UVMap' not in me.uv_layers:
                me.uv_layers.new(name='UVMap')
            me.materials.clear(); me.materials.append(m_mirror)
            big.add(o)
    det = big.build('Details')
    bpy.data.objects.remove(d1); bpy.data.objects.remove(d2)
    finish(det, 'Details', None)
    # Steering
    st_obj = next(o for o in groups['Steering'])
    Minv = st_obj.matrix_world.inverted()
    st = spd.build('Steering', sel_steer, inv=Minv)
    finish(st, 'Steering', m_det)
    st.matrix_world = st_obj.matrix_world.copy()
    st.parent = root
    # Glass
    gs = Soup()
    for o in glass:
        if 'UVMap' not in o.data.uv_layers:
            o.data.uv_layers.new(name='UVMap')
        gs.add(o)
    gl = gs.build('Glass')
    finish(gl, 'Glass', None)
    for m in gl.data.materials:
        m.use_backface_culling = False
    # Wheels: one shared mesh, four nodes
    spw = soups['Wheels']
    wf = spw.build('Wheel', None, inv=Matrix.Translation((-60.0, 0, 0)))
    me = wf.data
    me.uv_layers.remove(me.uv_layers['decal'])
    me.materials.clear(); me.materials.append(m_wh)
    me.polygons.foreach_set('material_index', [0] * len(me.polygons))
    done = {}
    for o in groups.get('Wheel', []):
        wn = o['wheel']
        if wn in done:
            continue
        n = bpy.data.objects.new(wn, wf.data)
        sc.collection.objects.link(n)
        n.matrix_world = o.matrix_world.copy()
        n.parent = root
        done[wn] = n; finals.append(n)
    wf.data.name = 'Wheel'
    bpy.data.objects.remove(wf)
    # triangle report
    rep = {}
    for o in finals:
        rep[o.name] = sum(len(p.vertices) - 2 for p in o.data.polygons)
    log('triangles', rep)
    # ------------------------------------------------------------------ export
    out_path = out_path or os.path.join(ROOT, 'out', KEY + '.glb')
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    for s in bpy.context.selected_objects:
        s.select_set(False)
    root.select_set(True)
    for o in finals:
        o.hide_render = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.gltf(filepath=out_path, export_format='GLB', use_selection=True, export_apply=False, export_yup=True,
                              export_tangents=True, export_normals=True, export_texcoords=True, export_materials='EXPORT',
                              export_image_format='JPEG', export_image_quality=90, export_cameras=False, export_lights=False,
                              export_animations=False, export_skins=False, export_morph=False, export_extras=False)
    log('exported', out_path, f'{os.path.getsize(out_path) / 1e6:.1f} MB, total {time.time() - t0:.0f}s')
    return out_path
