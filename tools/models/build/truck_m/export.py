"""Join the source parts, unwrap, bake (Cycles CPU), build the final materials and export the GLB."""
import bpy, bmesh, math, os, time, numpy as np
from mathutils import Matrix, Vector
import lib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXOUT = os.path.join(ROOT, 'tmp', 'tex', 'out')
KEY = 'truck_m'


def log(*a):
    print('[export]', *a, flush=True)


# ----------------------------------------------------------------------------- unwrap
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
        if 'uv_preset' in o:
            pv = np.array(o['uv_preset'], dtype=np.float64).reshape(-1, 2)
            li = np.zeros(nl, dtype=np.int32); me.loops.foreach_get('vertex_index', li)
            uv = pv[li] * td
        elif 'sym_n' in o:
            uv = sym_unwrap(o, td)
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
        me.uv_layers['UVMap'].data.foreach_set('uv', uv.astype(np.float32).ravel())
    return list(seen.keys())


def _smart(o, face_mask):
    """smart_project only the masked faces of o; returns the loop uv array (n_loops, 2)."""
    vl = bpy.context.view_layer
    me = o.data
    o.hide_viewport = False; o.hide_set(False)
    for s_ in bpy.context.selected_objects:
        s_.select_set(False)
    o.select_set(True); vl.objects.active = o
    me.polygons.foreach_set('select', face_mask.astype(bool))
    me.update()
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    try:
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    except Exception as e:
        log('smart_project failed', o.name, e)
    bpy.ops.object.mode_set(mode='OBJECT')
    o.select_set(False)
    nl = len(me.loops)
    uv = np.zeros(nl * 2); me.uv_layers['UVMap'].data.foreach_get('uv', uv)
    return uv.reshape(-1, 2)


def _face_areas(co, li, ls, lt, uv):
    """Per-face 3D and UV area (fan triangulation)."""
    nf = len(ls)
    a3 = np.zeros(nf); a2 = np.zeros(nf)
    for k in range(1, int(lt.max()) - 1):
        sel = np.nonzero(lt > k + 1)[0]
        i0 = ls[sel]; i1 = i0 + k; i2 = i0 + k + 1
        p0 = co[li[i0]]; p1 = co[li[i1]]; p2 = co[li[i2]]
        a3[sel] += 0.5 * np.linalg.norm(np.cross(p1 - p0, p2 - p0), axis=1)
        u0 = uv[i0]; u1 = uv[i1]; u2 = uv[i2]
        a2[sel] += 0.5 * np.abs((u1[:, 0] - u0[:, 0]) * (u2[:, 1] - u0[:, 1]) - (u1[:, 1] - u0[:, 1]) * (u2[:, 0] - u0[:, 0]))
    return a3, a2


def sym_unwrap(o, td):
    """Rotationally symmetric mesh (n sectors about local Z): unwrap sector 0 only and give every other sector
    the same UVs, so the n copies overlap in the atlas and get n times the texel density."""
    from mathutils import kdtree
    me = o.data
    n = int(o['sym_n']); ph = math.radians(float(o['sym_phase']))
    step = 2 * math.pi / n
    nv = len(me.vertices); nl = len(me.loops); nf = len(me.polygons)
    co = np.zeros(nv * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    li = np.zeros(nl, dtype=np.int32); me.loops.foreach_get('vertex_index', li)
    ls = np.zeros(nf, dtype=np.int32); me.polygons.foreach_get('loop_start', ls)
    lt = np.zeros(nf, dtype=np.int32); me.polygons.foreach_get('loop_total', lt)
    cen = np.zeros(nf * 3); me.polygons.foreach_get('center', cen); cen = cen.reshape(-1, 3)
    ang = np.arctan2(cen[:, 1], cen[:, 0]) - ph
    sec = np.floor(np.mod(ang, 2 * math.pi) / step + 1e-9).astype(int) % n
    m0 = sec == 0
    uv0 = _smart(o, m0)
    a3, a2 = _face_areas(co, li, ls, lt, uv0)
    k0 = math.sqrt(a3[m0].sum() / max(a2[m0].sum(), 1e-12)) * td
    uv = np.zeros((nl, 2))
    for f in np.nonzero(m0)[0]:
        uv[ls[f]:ls[f] + lt[f]] = uv0[ls[f]:ls[f] + lt[f]] * k0
    f0 = np.nonzero(m0)[0]
    kd = kdtree.KDTree(len(f0))
    for i, f in enumerate(f0):
        kd.insert(cen[f], i)
    kd.balance()
    matched = m0.copy()
    for f in np.nonzero(~m0)[0]:
        a = -sec[f] * step
        c, s_ = math.cos(a), math.sin(a)
        Rm = np.array([[c, -s_, 0], [s_, c, 0], [0, 0, 1]])
        p = Rm @ cen[f]
        _, idx, d = kd.find(p)
        if idx is None or d > 1e-4:
            continue
        g = f0[idx]
        if lt[g] != lt[f]:
            continue
        gv = co[li[ls[g]:ls[g] + lt[g]]]
        ok = True
        for j in range(lt[f]):
            q = Rm @ co[li[ls[f] + j]]
            dd = np.linalg.norm(gv - q, axis=1)
            jj = int(np.argmin(dd))
            if dd[jj] > 1e-4:
                ok = False; break
            uv[ls[f] + j] = uv[ls[g] + jj]
        if ok:
            matched[f] = True
    rest = ~matched
    log(f'sym unwrap {o.name}: {nf} faces, sector0 {int(m0.sum())}, folded {int(matched.sum() - m0.sum())}, unmatched {int(rest.sum())}')
    if rest.any():
        uv1 = _smart(o, rest)
        a3b, a2b = _face_areas(co, li, ls, lt, uv1)
        k1 = math.sqrt(a3b[rest].sum() / max(a2b[rest].sum(), 1e-12)) * td
        x0 = uv[:, 0].max() + 1.0
        for f in np.nonzero(rest)[0]:
            sl = slice(ls[f], ls[f] + lt[f])
            uv[sl] = uv1[sl] * k1 + np.array([x0, 0.0])
    me.polygons.foreach_set('select', np.ones(nf, dtype=bool))
    return uv - uv.min(axis=0)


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
        fin = np.isfinite(co).all(axis=1)
        sel = sel & fin[self.tri].all(axis=1)
        self.last_sel = None
        # Exact duplicate triangles (same three vertices) are what mesh.validate() deletes, and that is what made the
        # glTF exporter call the joined Details mesh 'not valid'. Same winding: drop the copy. Opposite winding
        # (a deliberately two-sided sheet): keep it, on its own copy of the vertices.
        T = self.tri
        r = np.argmin(T, axis=1)
        cyc = np.stack([T[np.arange(len(T)), (r + k) % 3] for k in range(3)], axis=1)   # rotate min first, winding kept
        idx = np.nonzero(sel)[0]
        _, first = np.unique(cyc[idx], axis=0, return_index=True)
        keep = np.zeros(len(T), dtype=bool); keep[idx[first]] = True
        ndup = int(sel.sum() - keep.sum())
        sel = keep
        key = np.sort(T, axis=1)
        idx = np.nonzero(sel)[0]
        _, first, inv_, cnt = np.unique(key[idx], axis=0, return_index=True, return_inverse=True, return_counts=True)
        inv_ = inv_.ravel()
        second = idx[(cnt[inv_] > 1) & (np.arange(len(idx)) != first[inv_])]
        ntwo = len(second)
        if ntwo:
            newv = np.arange(len(co), len(co) + ntwo * 3).reshape(-1, 3)
            co = np.vstack([co, co[T[second].ravel()]])
            T = T.copy(); T[second] = newv
        self.last_sel = sel
        tri = T[sel]; nor = self.nor[sel].reshape(-1, 3); uv = self.uv[sel].reshape(-1, 2); duv = self.duv[sel].reshape(-1, 2)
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
        me.normals_split_custom_set(nor.astype(np.float32).tolist())
        bad = me.validate(verbose=False, clean_customdata=False)
        log(f'mesh {name}: {nt} tris, dropped {ndup} duplicate tris, split {ntwo} two-sided, validate() changed mesh: {bad}')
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


def pack(ob, margin):
    vl = bpy.context.view_layer
    for s in bpy.context.selected_objects:
        s.select_set(False)
    ob.select_set(True); vl.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    t = time.time()
    try:
        bpy.ops.uv.pack_islands(rotate=True, rotate_method='CARDINAL', scale=True, merge_overlap=True, margin_method='FRACTION', margin=margin, shape_method='AABB')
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
        elif mode == 'emit_rough':
            v = bsdf.inputs['Roughness'].default_value
            em.inputs['Color'].default_value = (v, v, v, 1)
        elif mode == 'emit_metal':
            v = bsdf.inputs['Metallic'].default_value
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
        # neutral white paint: only AO / gap shading and a touch of grime in the creases
        g = 0.95 * (0.915 + 0.085 * np.clip(ao1 * 1.2, 0, 1) ** 1.5)
        base = np.stack([g, g, g], axis=-1)
        base = lin2srgb(base)
        rough = np.clip(0.35 + 0.10 * (1 - ao1) ** 2, 0, 1)[..., None] * np.ones(3)
        metal = np.zeros_like(rough)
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
def run(size=2048, ao_samples=24, quick=False, out_path=None):
    t0 = time.time()
    sc = bpy.context.scene
    objs = [o for o in lib.OBJS if o.type == 'MESH']
    groups = {}
    for o in objs:
        groups.setdefault(o['grp'], []).append(o)
    # mirror faces are kept apart
    def is_mirror(o):
        return o.name.startswith('mirrorface_')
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
                # bake the two wheels far away from the truck and from each other
                M = Matrix.Translation((60.0 + (4.0 if tag else 0.0), 0.0, 0.0))
            sp.add(o, off[o.data.name], tag, M)
        ob = sp.build('J_' + gname)
        log(f'{gname}: {len(gobjs)} objects, {len(sp.tri)} tris, joined in {time.time() - t:.1f}s')
        uv = pack(ob, 0.0025 if gname != 'Wheels' else 0.004)
        # store packed uvs back into the soup (per loop, same order)
        full = sp.uv.copy(); full[sp.last_sel] = uv.reshape(-1, 3, 2).astype(np.float64)
        sp.uv = full
        soups[gname] = sp; joined[gname] = ob
    # texel density report
    for gname, ob in joined.items():
        a3, a2 = mesh_areas(ob.data, soups[gname].uv[soups[gname].last_sel].reshape(-1, 2))
        log(f'{gname}: area {a3:.1f} m2, uv fill {a2 * 100:.0f}%, mean density {size * math.sqrt(a2 / max(a3, 1e-9)):.0f} px/m')
    # bake each joined object; hide the source parts of the group being baked
    tex = {}
    for gname, ob in joined.items():
        for o in atlas_groups[gname]:
            o.hide_render = True
        if gname == 'Wheels':
            pass
        tex[gname] = bake_group(ob, gname if gname != 'Paint' else 'Body', size, ao_samples, paint=(gname == 'Paint'), quick=quick)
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
    root = bpy.data.objects.new('Truck_M', None)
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
    # Wheels: two meshes, ten nodes
    spw = soups['Wheels']
    wf = spw.build('Wheel_Front', spw.tag == 0, inv=Matrix.Translation((-60.0, 0, 0)))
    wr = spw.build('Wheel_Rear', spw.tag == 1, inv=Matrix.Translation((-64.0, 0, 0)))
    for w in (wf, wr):
        me = w.data
        me.uv_layers.remove(me.uv_layers['decal'])
        me.materials.clear(); me.materials.append(m_wh)
        me.polygons.foreach_set('material_index', [0] * len(me.polygons))
    done = {}
    for o in groups.get('Wheel', []):
        wn = o['wheel']
        if wn in done:
            continue
        src = wf if o['wheel_mesh'] == 'Front' else wr
        n = bpy.data.objects.new(wn, src.data)
        sc.collection.objects.link(n)
        n.matrix_world = o.matrix_world.copy()
        n.parent = root
        done[wn] = n; finals.append(n)
    wf.data.name = 'Wheel_Front'; wr.data.name = 'Wheel_Rear'
    bpy.data.objects.remove(wf); bpy.data.objects.remove(wr)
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
