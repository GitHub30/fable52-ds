"""UV atlases, texture baking (Cycles, CPU, 2 threads), game materials and GLB export."""
import os, math, time, numpy as np
import bpy
from PIL import Image, ImageDraw, ImageFilter
import shapely, shapely.geometry as sg, shapely.ops as so
import bl, mats, panels, wheel as wheelmod

T0 = time.time()
def log(*a): print(f'[fin {time.time() - T0:6.1f}s]', *a, flush=True)

RES = 2048
GLASS = ('glass_window', 'glass_clear', 'lens_red', 'lens_amber', 'lens_clear')


def cyc(P):
    P = np.asarray(P, float)
    return np.stack([P[:, 2], P[:, 0], P[:, 1]], -1)


def texw(p):
    n = p.name
    if p.mat == 'plate_tex': return 12.0
    if p.mat in ('screen_meter', 'screen_center'): return 5.0
    if p.mat == 'grille_mesh': return 2.0
    if n.startswith(('underbody', 'wh_', 'gap_backing', 'hub', 'arm', 'strut', 'caliper')): return 0.35
    if n.startswith(('liner', 'floor', 'cover', 'bulkhead', 'bench_base', 'seat_d_base', 'seat_p_base')): return 0.75
    if n.startswith(('lamp', 'mirror', 'fh_', 'rh_', 'slit', 'lgrille', 'wiper', 'frame', 'frit', 'trim', 'mould', 'sill')): return 1.4
    return 1.0


def clean_faces(P, F):
    """Drop triangles that would make an invalid mesh: repeated corners, zero area, and exact duplicates."""
    keep = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    a = np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1)
    keep &= a > 1e-12
    srt = np.sort(F, axis=1)
    _, first = np.unique(srt, axis=0, return_index=True)
    uniq = np.zeros(len(F), bool); uniq[first] = True
    keep &= uniq
    if (~keep).sum(): log('clean_faces dropped', int((~keep).sum()))
    return F[keep], keep


SRCOK = {}


def src_uv_ok(p):
    """True when a part already carries a near-isometric UV layout (chart sheets, ribbons, walls): use it as islands."""
    if p.mat in ('plate_tex', 'screen_meter', 'screen_center') or len(p.F) == 0: return False
    A = p.P[p.F]; U = p.uv[p.F]
    a3 = 0.5 * np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1)
    e1 = U[:, 1] - U[:, 0]; e2 = U[:, 2] - U[:, 0]
    a2 = 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    ok = a3 > 1e-10
    if ok.sum() < 4: return False
    r = a2[ok] / a3[ok]
    ext = np.ptp(p.uv, axis=0)
    fill = a2.sum() / max(ext[0] * ext[1], 1e-12)                 # sparse layouts (long thin strips, rings) pack badly as AABBs
    return bool(0.6 < np.median(r) < 1.6 and ((r < 0.2) | (r > 5)).mean() < 0.02 and ext.max() < 1.2 and fill > 0.35)


def mesh_obj(name, parts, convert=None, loop_uv=None):
    """One object from parts; one material slot per source material; UV layer 'src' (per-loop if loop_uv given)."""
    names = []; P = []; N = []; F = []; UV = []; MI = []; W = []; OK = []; k = 0
    for p in parts:
        if p.mat not in names: names.append(p.mat)
        P.append(p.P); N.append(p.N); F.append(p.F + k); UV.append(p.uv)
        MI.append(np.full(len(p.F), names.index(p.mat))); W.append(np.full(len(p.F), texw(p))); k += len(p.P)
        OK.append(np.full(len(p.F), src_uv_ok(p)))
    OK = np.concatenate(OK)
    P = np.vstack(P); N = np.vstack(N); F = np.vstack(F); UV = np.vstack(UV); MI = np.concatenate(MI); W = np.concatenate(W)
    N = np.nan_to_num(N)
    F, keep = clean_faces(P, F)
    MI = MI[keep]; W = W[keep]; OK = OK[keep]
    if convert: P = convert(P); N = convert(N)
    ob = bl.make_mesh(name, P, F, N, None)
    me = ob.data
    for n in names: me.materials.append(mats.get(n))
    me.polygons.foreach_set('material_index', MI.astype(np.int32))
    uvl = me.uv_layers.new(name='src')
    luv = UV[F.ravel()] if loop_uv is None else loop_uv[np.repeat(keep, 3)]
    uvl.data.foreach_set('uv', luv.astype(np.float32).ravel())
    ob['texw'] = 0
    SRCOK[name] = OK
    return ob, W


def only(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


# ------------------------------------------------------------------------------------------ body UVs
def body_loop_uv(parts, sk):
    out = []
    for p in parts:
        uv = p.uv; Fc = p.F
        if p.mat == 'paint_x':
            lo = p.P.min(0); sz = np.maximum(p.P.max(0) - lo, 1e-6)
            q = np.stack([0.87 + 0.11 * (p.P[:, 0] - lo[0]) / sz[0], 0.4975 + 0.005 * (p.P[:, 2] - lo[2]) / sz[2]], -1)
            out.append(q[Fc.ravel()]); continue
        if p.name.endswith('_fl'):
            t = np.mod(uv[:, 1], 1000.0)
            q = np.stack([0.02 + 0.80 * (p.P[:, 0] + 1.72) / 3.44, 0.4972 + 0.0056 * t], -1)
            out.append(q[Fc.ravel()]); continue
        right_f = (uv[Fc][:, :, 1] > 500).any(1)
        v = np.mod(uv[:, 1], 1000.0)
        u = 0.004 + 0.992 * uv[:, 0] / sk.A1
        vl = 0.004 + 0.488 * v / sk.V1
        q = np.stack([u[Fc], np.where(right_f[:, None], 1.0 - vl[Fc], vl[Fc])], -1)        # (nf, 3, 2)
        out.append(q.reshape(-1, 2))
    return np.vstack(out)


def body_lines(sk, faces, names):
    """Panel-gap shading mask (RES x RES, 0..1) drawn from the cut lines of the painted faces, both halves."""
    im = Image.new('L', (RES, RES), 0); d = ImageDraw.Draw(im)
    box = panels.chart_box(sk).buffer(-0.003)
    for n in names:
        b = faces[n].boundary.intersection(box)
        for g in getattr(b, 'geoms', [b]):
            if g.geom_type != 'LineString' or g.length < 0.01: continue
            c = np.asarray(g.coords)
            u = (0.004 + 0.992 * c[:, 0] / sk.A1) * RES
            vl = 0.004 + 0.488 * c[:, 1] / sk.V1
            for vv in (vl, 1.0 - vl):
                d.line([(float(a), float((1 - b_) * RES)) for a, b_ in zip(u, vv)], fill=255, width=3)
    im = im.filter(ImageFilter.GaussianBlur(1.6))
    return np.asarray(im, np.float32) / 255.0


# ------------------------------------------------------------------------------------------ baking
def new_img(name, col, srgb, res=RES):
    img = bpy.data.images.new(name, res, res, alpha=False)
    img.generated_color = (*col, 1)
    img.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'
    return img


def pix(img):
    buf = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(buf)
    return buf.reshape(img.size[1], img.size[0], 4)[::-1, :, :3]         # top row first


def set_targets(obs, img):
    for ob in obs:
        for m in ob.data.materials:
            nt = m.node_tree
            n = nt.nodes.get('BAKE') or nt.nodes.new('ShaderNodeTexImage')
            n.name = 'BAKE'; n.image = img
            for x in nt.nodes: x.select = False
            n.select = True; nt.nodes.active = n


def emit_mode(obs, mode):
    for ob in obs:
        for m in ob.data.materials:
            nt = m.node_tree
            out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
            if mode is None:
                nt.links.new(b.outputs[0], out.inputs[0]); continue
            e = nt.nodes.get('EMIT') or nt.nodes.new('ShaderNodeEmission'); e.name = 'EMIT'
            for l in list(e.inputs[0].links): nt.links.remove(l)
            if mode == 'bc':
                src = nt.nodes.get('srcimg')
                if src: nt.links.new(src.outputs[0], e.inputs[0])
                else: e.inputs[0].default_value = tuple(b.inputs['Base Color'].default_value)
            else:
                e.inputs[0].default_value = (1.0, b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value, 1.0)
            nt.links.new(e.outputs[0], out.inputs[0])


def bake(sc, obs, kind, img, samples=1):
    set_targets(obs, img)
    sc.cycles.samples = samples
    for i, ob in enumerate(obs):
        only([ob])
        bpy.ops.object.bake(type=kind, margin=6, use_clear=(i == 0), normal_space='TANGENT')


def bake_set(sc, obs, tag, ao_samples, ao_dist, normal=True, res=RES):
    """Bake base colour, roughness/metallic, AO and (optionally) normals of the source materials into new images."""
    bc = new_img(tag + '_bc', (0.03, 0.03, 0.03), True, res); rm = new_img(tag + '_rm', (1, 0.6, 0), False, res)
    ao = new_img(tag + '_ao', (1, 1, 1), False, res); nm = new_img(tag + '_n', (0.5, 0.5, 1.0), False, res)
    emit_mode(obs, 'bc'); bake(sc, obs, 'EMIT', bc); log(tag, 'basecolour')
    emit_mode(obs, 'rm'); bake(sc, obs, 'EMIT', rm)
    emit_mode(obs, None)
    sc.world.light_settings.distance = ao_dist
    bake(sc, obs, 'AO', ao, ao_samples); log(tag, 'ao')
    if normal:
        bake(sc, obs, 'NORMAL', nm, 1); log(tag, 'normal')
    return pix(bc), pix(rm), pix(ao), pix(nm)


def save(arr, path):
    Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path)
    return path


def unwrap(obs, weights, margin=0.0016):
    """Smart-project all objects together, equalise texel density, apply per-face weights, pack into one atlas."""
    for ob in obs:
        uvl = ob.data.uv_layers.new(name='UVMap'); ob.data.uv_layers.active = uvl; uvl.active_render = True
    only(obs)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(72), island_margin=0.0, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    nsrc = 0
    for ob in obs:
        ok = SRCOK.get(ob.name)
        me = ob.data
        if ok is None or not ok.any() or 'src' not in me.uv_layers: continue
        buf = np.empty(len(me.loops) * 2, np.float32); me.uv_layers['UVMap'].data.foreach_get('uv', buf)
        src = np.empty(len(me.loops) * 2, np.float32); me.uv_layers['src'].data.foreach_get('uv', src)
        lk = np.repeat(ok, 3)
        b2 = buf.reshape(-1, 2); s2 = src.reshape(-1, 2); b2[lk] = s2[lk]
        me.uv_layers['UVMap'].data.foreach_set('uv', b2.ravel()); nsrc += int(ok.sum())
    log('faces keeping their own isometric UVs', nsrc)
    only(obs)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    for ob, w in zip(obs, weights):
        me = ob.data; uvl = me.uv_layers['UVMap']
        buf = np.empty(len(me.loops) * 2, np.float32); uvl.data.foreach_get('uv', buf)
        lw = np.repeat(w, 3).astype(np.float32)
        buf = (buf.reshape(-1, 2) * lw[:, None]).ravel()
        uvl.data.foreach_set('uv', buf)
    only(obs)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
    try:
        bpy.ops.uv.pack_islands(rotate=True, margin=margin, shape_method='AABB', scale=True, margin_method='FRACTION')
    except TypeError:
        bpy.ops.uv.pack_islands(rotate=True, margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')
    lo = np.array([9.0, 9.0]); hi = -lo
    for ob in obs:
        buf = np.empty(len(ob.data.loops) * 2, np.float32); ob.data.uv_layers['UVMap'].data.foreach_get('uv', buf)
        b = buf.reshape(-1, 2); lo = np.minimum(lo, b.min(0)); hi = np.maximum(hi, b.max(0))
    return lo, hi


# ------------------------------------------------------------------------------------------ wheel textures
def wheel_paint(bc, orm, nrm):
    """Add tread and sidewall relief to the wheel textures (numpy)."""
    H = np.zeros((RES, RES), np.float32)                       # height in metres, image rows top first, v up
    px = np.arange(RES) + 0.5
    U, V = np.meshgrid(px / RES, 1.0 - px / RES)               # V[row]
    N = np.zeros((RES, RES, 3), np.float32); N[..., 2] = 1.0
    A = wheelmod.REG_A; B = wheelmod.REG_B; C = wheelmod.REG_C; sc_ = wheelmod.SC_A
    groove = np.zeros((RES, RES), np.float32)
    # tread: circumferential grooves and angled sipes
    inC = (V >= C[1]) & (V <= C[3])
    TQ, TW = wheelmod.TREAD_Q, wheelmod.TREAD_W
    t = (V - C[1]) / (C[3] - C[1]); x = U * TQ; y = t * TW
    g = np.zeros_like(H)
    for c_, w_ in ((0.28, 0.008), (0.50, 0.009), (0.72, 0.008)):
        g = np.maximum(g, np.clip(1.0 - np.abs(t - c_) * TW / (w_ / 2), 0, 1) ** 0.5)
    per = TQ / 16
    ph = ((x + 0.35 * np.abs(y - TW / 2)) % per) / per
    sip = np.clip(1.0 - np.abs(ph - 0.5) * per / 0.0022, 0, 1) * ((np.abs(t - 0.5) > 0.24) | ((np.abs(t - 0.5) < 0.19) & (np.abs(t - 0.5) > 0.03)))
    g = np.maximum(g, 0.8 * sip)
    Hc = -0.004 * g
    gy, gx = np.gradient(Hc, TW / ((C[3] - C[1]) * RES), TQ / RES)
    nx = -gx; ny = gy                                           # rows run downwards: +v is -row
    n = np.stack([nx, ny, np.ones_like(nx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    N[inC] = n[inC]; groove[inC] = g[inC]
    # sidewalls: concentric ridges and fine radial ribs
    for reg in (A, B):
        cu = (reg[0] + reg[2]) / 2; cv = (reg[1] + reg[3]) / 2
        X = (U - cu) / sc_; Z = (V - cv) / sc_; r = np.hypot(X, Z); th = np.arctan2(Z, X)
        r0, r1 = wheelmod.SIDEWALL
        ins = (r > r0) & (r < r1) & (U >= reg[0]) & (U <= reg[2]) & (V >= reg[1]) & (V <= reg[3])
        h = 0.0012 * np.exp(-0.5 * ((r - r0 - 0.007) / 0.0025) ** 2) + 0.0008 * np.exp(-0.5 * ((r - r0 - 0.036) / 0.0015) ** 2) + 0.0008 * np.exp(-0.5 * ((r - r1 + 0.0075) / 0.0015) ** 2)
        band = np.clip(1 - np.abs(r - r0 - 0.051) / 0.009, 0, 1) ** 0.5
        h = h + 0.0005 * band * (0.5 + 0.5 * np.cos(th * 150))
        pitch = 1.0 / (sc_ * RES)
        gy, gx = np.gradient(h.astype(np.float32), pitch, pitch)
        n = np.stack([-gx, gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
        N[ins] = n[ins]
    nrm2 = nrm * 2 - 1
    flat = np.abs(nrm2[..., 2] - 1) < 0.02
    out = np.where((N[..., 2:3] < 0.9999) | flat[..., None], N, nrm2)
    out = out / np.linalg.norm(out, axis=-1, keepdims=True)
    orm = orm.copy(); bc = bc.copy()
    orm[..., 0] *= (1 - 0.65 * groove); bc *= (1 - 0.45 * groove)[..., None]
    return bc, orm, out * 0.5 + 0.5


# ------------------------------------------------------------------------------------------ game materials
def gltf_group():
    ng = bpy.data.node_groups.get('glTF Material Output')
    if ng: return ng
    ng = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    ng.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    ng.nodes.new('NodeGroupInput')
    return ng


def game_mat(name, bc, orm, nrm):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    def tex(path, srgb):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(path, check_existing=True)
        t.image.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'; return t
    tb = tex(bc, True); nt.links.new(tb.outputs[0], b.inputs['Base Color'])
    to = tex(orm, False); sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(to.outputs[0], sp.inputs[0])
    nt.links.new(sp.outputs[1], b.inputs['Roughness']); nt.links.new(sp.outputs[2], b.inputs['Metallic'])
    g = nt.nodes.new('ShaderNodeGroup'); g.node_tree = gltf_group(); nt.links.new(sp.outputs[0], g.inputs[0])
    tn = tex(nrm, False); nmn = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tn.outputs[0], nmn.inputs['Color'])
    nt.links.new(nmn.outputs[0], b.inputs['Normal'])
    return m


def plain_mat(name, src):
    col, rough, metal, alpha, ex = mats.MATS[src]
    old = bpy.data.materials.get(name)
    if old: old.name = 'srcold_' + name
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if alpha < 1:
        b.inputs['Alpha'].default_value = alpha
        try: m.surface_render_method = 'BLENDED'
        except Exception: pass
        try: m.blend_method = 'BLEND'
        except Exception: pass
        m.use_backface_culling = False
    return m


def set_single(ob, mat, drop_src=True):
    me = ob.data
    me.materials.clear(); me.materials.append(mat)
    me.polygons.foreach_set('material_index', np.zeros(len(me.polygons), np.int32))
    if drop_src and 'src' in me.uv_layers and len(me.uv_layers) > 1: me.uv_layers.remove(me.uv_layers['src'])
    me.update()


# ------------------------------------------------------------------------------------------ main entry
def run(parts, sk, faces, paint_names, wheel_matrix, steer_matrix, wheels, out_glb, texdir, ao_samples=24):
    os.makedirs(texdir, exist_ok=True)
    sc = bl.reset()
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 2
    sc.cycles.use_denoising = False
    sc.world = bpy.data.worlds.new('W')
    G = {}
    for p in parts: G.setdefault(p.group, []).append(p)
    det = [p for p in G['Details'] if p.mat != 'mirror']
    d1 = [p for p in det if getattr(p, 'atlas', 1) == 1]; d2 = [p for p in det if getattr(p, 'atlas', 1) == 2]
    mir = [p for p in G['Details'] if p.mat == 'mirror']
    # ---- source objects
    body, _ = mesh_obj('Body', G['Body'], loop_uv=body_loop_uv(G['Body'], sk))
    body.data.uv_layers['src'].name = 'UVMap'
    o1, w1 = mesh_obj('Det1', d1); o2, w2 = mesh_obj('Det2', d2)
    stw, ws_ = mesh_obj('Steering', G['Steering'], convert=cyc); stw.matrix_world = steer_matrix
    whl, _ = mesh_obj('WheelSrc', G['Wheel'], convert=cyc); whl.data.uv_layers['src'].name = 'UVMap'
    whl.matrix_world = wheel_matrix('Wheel_FL')
    wcopies = []
    for wn in wheels:
        if wn == 'Wheel_FL': continue
        o = bpy.data.objects.new('tmp_' + wn, whl.data); sc.collection.objects.link(o); o.matrix_world = wheel_matrix(wn); wcopies.append(o)
    glass, _ = mesh_obj('Glass', G['Glass']); glass.hide_render = True
    mob, _ = mesh_obj('Mirrors', mir)
    log('objects')
    # ---- atlases
    lo, hi = unwrap([o1, stw], [w1, ws_]); log('atlas 1 packed', lo, hi)
    lo, hi = unwrap([o2], [w2]); log('atlas 2 packed', lo, hi)
    # ---- bakes
    P = lambda n: os.path.join(texdir, n)
    bc, rm, ao, nm = bake_set(sc, [o1, stw], 'd1', ao_samples, 0.6)
    aoc = np.clip(ao[..., :1], 0, 1)
    save(bc * (0.55 + 0.45 * aoc), P('Details_BaseColor.png')); save(np.concatenate([aoc, rm[..., 1:3]], -1), P('Details_ORM.png')); save(nm, P('Details_Normal.png'))
    bc, rm, ao, nm = bake_set(sc, [o2], 'd2', ao_samples, 0.22)
    aoc = np.clip(ao[..., :1], 0, 1)
    save(bc * (0.6 + 0.4 * aoc), P('Details2_BaseColor.png')); save(np.concatenate([aoc, rm[..., 1:3]], -1), P('Details2_ORM.png')); save(nm, P('Details2_Normal.png'))
    # body: AO only; the rest is painted
    aoi = new_img('body_ao', (1, 1, 1), False)
    sc.world.light_settings.distance = 0.7
    bake(sc, [body], 'AO', aoi, ao_samples); log('body ao')
    a = np.clip(pix(aoi)[..., 0], 0, 1)
    lines = body_lines(sk, faces, paint_names)
    rows = (np.arange(RES) + 0.5) / RES; vv = 1.0 - rows
    strip = (vv > 0.4955) & (vv < 0.5045)
    a[strip, :] = 1.0; lines[strip, :] = 0.0
    rng = np.random.default_rng(3)
    dirt = np.asarray(Image.fromarray((rng.random((64, 64)) * 255).astype(np.uint8)).resize((RES, RES), Image.BICUBIC), np.float32) / 255.0
    low = np.clip(1.0 - np.minimum(vv, 1 - vv) / 0.07, 0, 1)[:, None]            # lower body edge (v small in the chart)
    shade = (1.0 - 0.42 * (1 - a) ** 1.1) * (1.0 - 0.5 * lines) * (1.0 - 0.035 * low * dirt)
    col = 0.945 * shade
    bcb = np.stack([col, col, col * 0.995], -1)
    ormb = np.stack([np.clip(a * (1 - 0.6 * lines), 0, 1), np.full_like(a, 0.35) + 0.06 * low * dirt, np.zeros_like(a)], -1)
    # strip: gap gradient (u < 0.84) and plain white patch (u > 0.86)
    cols = (np.arange(RES) + 0.5) / RES
    sr = np.where(strip)[0]
    tgrad = (vv[sr] - 0.4972) / 0.0056                                               # 0 at the surface edge, 1 at the flange bottom
    gcol = np.clip(0.30 - 0.27 * np.clip(tgrad, 0, 1), 0.02, 1.0)
    for k, r in enumerate(sr):
        bcb[r, cols < 0.85] = gcol[k]; ormb[r, cols < 0.85] = (0.25, 0.6, 0.0)
        bcb[r, cols >= 0.85] = 0.945; ormb[r, cols >= 0.85] = (1.0, 0.35, 0.0)
    save(bcb, P('Paint_BaseColor.png')); save(ormb, P('Paint_ORM.png'))
    flatn = np.zeros((1024, 1024, 3), np.float32); flatn[..., 0] = 0.5; flatn[..., 1] = 0.5; flatn[..., 2] = 1.0
    save(flatn, P('Paint_Normal.png'))
    # wheel: isolated bake + painted relief
    for o in [body, o1, o2, stw, mob] + wcopies: o.hide_render = True
    bc, rm, ao, nm = bake_set(sc, [whl], 'wh', ao_samples, 0.25, normal=False)
    aoc = np.clip(ao[..., :1], 0, 1)
    bcw, ormw, nw = wheel_paint(bc * (0.6 + 0.4 * aoc), np.concatenate([aoc, rm[..., 1:3]], -1), nm)
    save(bcw, P('Wheels_BaseColor.png')); save(ormw, P('Wheels_ORM.png')); save(nw, P('Wheels_Normal.png'))
    for o in [body, o1, o2, stw, mob] + wcopies: o.hide_render = False
    glass.hide_render = False
    log('textures written')
    # ---- game materials and final objects
    M = {n: game_mat(n, P(f'{t}_BaseColor.png'), P(f'{t}_ORM.png'), P(f'{t}_Normal.png'))
         for n, t in (('M_Paint', 'Paint'), ('M_Details', 'Details'), ('M_Details2', 'Details2'), ('M_Wheels', 'Wheels'))}
    set_single(body, M['M_Paint']); set_single(o1, M['M_Details']); set_single(o2, M['M_Details2']); set_single(stw, M['M_Details'])
    set_single(whl, M['M_Wheels'])
    mm = plain_mat('M_mirror', 'mirror')
    mob.data.materials.clear(); mob.data.materials.append(mm)
    mob.data.uv_layers['src'].name = 'UVMap'
    for i, n in enumerate([m_.get('src') for m_ in glass.data.materials]):
        glass.data.materials[i] = plain_mat(mats.GAME_NAME[n], n)
    glass.data.uv_layers['src'].name = 'UVMap'
    only([o1, o2, mob]); bpy.context.view_layer.objects.active = o1
    bpy.ops.object.join(); o1.name = 'Details'; o1.data.name = 'Details'
    whl.name = 'Wheel_FL'; whl.data.name = 'Wheel'
    for o, wn in zip(wcopies, [w for w in wheels if w != 'Wheel_FL']): o.name = wn
    root = bpy.data.objects.new('kei', None); sc.collection.objects.link(root)
    for o in [body, o1, glass, whl, stw] + wcopies:
        mw = o.matrix_world.copy(); o.parent = root; o.matrix_world = mw
    for m_ in list(bpy.data.materials):
        if m_.users == 0: bpy.data.materials.remove(m_)
    for o in [body, o1, glass, whl, stw]:
        bad = o.data.validate(verbose=True, clean_customdata=False)
        log('validate', o.name, 'fixed problems' if bad else 'ok')
    bpy.ops.object.select_all(action='DESELECT')
    kw = dict(filepath=out_glb, export_format='GLB', export_yup=True, export_apply=False, export_texcoords=True, export_normals=True,
              export_tangents=False, export_materials='EXPORT', export_cameras=False, export_lights=False, export_animations=False,
              export_skins=False, export_morph=False, export_extras=False, use_selection=False)
    try:
        bpy.ops.export_scene.gltf(**kw)
    except TypeError as e:
        log('export retry', e)
        bpy.ops.export_scene.gltf(filepath=out_glb, export_format='GLB', export_yup=True, export_cameras=False, export_lights=False, export_animations=False)
    log('exported', out_glb, os.path.getsize(out_glb) // 1024, 'kB')
    return out_glb
