"""Assemble the minivan, unwrap, bake the texture atlases and export out/minivan.glb.
Run:  venv/bin/python build/build.py [--size 2048] [--ao 16]"""
import sys, os, math, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bpy, numpy as np
from mathutils import Matrix
from PIL import Image, ImageDraw, ImageFont
import bl, surf, body, exterior, interior, wheel
from skin import Part
from prims import xform, frame_from

FONT = '/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf'
TEX = os.path.join(ROOT, 'work', 'tex'); os.makedirs(TEX, exist_ok=True)
L = surf.L
T0 = time.time()


def log(*a):
    print('[%6.1fs]' % (time.time() - T0), *a, flush=True)


def opt(name, default):
    return type(default)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


# ----------------------------------------------------------------------------- source pictures
def plate_image(path):
    W, H = 1024, 512
    im = Image.new('RGB', (W, H), (238, 238, 232)); d = ImageDraw.Draw(im)
    g = (22, 92, 48)
    d.rounded_rectangle([6, 6, W - 7, H - 7], 26, outline=(150, 150, 146), width=5)
    f1 = ImageFont.truetype(FONT, 132); f2 = ImageFont.truetype(FONT, 250); f3 = ImageFont.truetype(FONT, 120)
    t = 'わかば 500'
    w = d.textlength(t, font=f1); d.text(((W - w) / 2, 34), t, font=f1, fill=g)
    d.text((70, 270), 'あ', font=f3, fill=g)
    t = '20-26'; w = d.textlength(t, font=f2); d.text((W - w - 70, 196), t, font=f2, fill=g)
    for x in (120, W - 120):
        d.ellipse([x - 20, 70, x + 20, 110], fill=(170, 172, 170), outline=(110, 110, 110), width=3)
    im.save(path)


def screen_image(path, kind):
    if kind == 'centre':
        W, H = 1024, 612
        im = Image.new('RGB', (W, H), (14, 22, 34)); d = ImageDraw.Draw(im)
        rng = np.random.default_rng(3)
        d.rectangle([150, 0, W, H], fill=(26, 40, 54))
        for i in range(9):
            y = int(rng.uniform(40, H - 40)); d.line([(150, y), (W, y + int(rng.uniform(-90, 90)))], fill=(58, 76, 92), width=int(rng.uniform(4, 12)))
            x = int(rng.uniform(190, W - 30)); d.line([(x, 0), (x + int(rng.uniform(-120, 120)), H)], fill=(58, 76, 92), width=int(rng.uniform(4, 12)))
        d.line([(300, H), (420, 380), (610, 330), (700, 150), (900, 60)], fill=(60, 150, 235), width=14)
        d.polygon([(420, 380), (402, 418), (438, 418)], fill=(240, 240, 240))
        d.rectangle([0, 0, 150, H], fill=(10, 14, 20))
        for i in range(5):
            d.rounded_rectangle([38, 44 + i * 112, 112, 118 + i * 112], 14, fill=(40, 52, 66) if i else (50, 120, 200))
        d.rectangle([150, H - 70, W, H], fill=(10, 14, 20))
        f = ImageFont.truetype(FONT, 34)
        d.text((180, H - 56), '22.5°C   AUTO   22.5°C', font=f, fill=(210, 215, 220)); d.text((W - 150, 16), '10:26', font=f, fill=(225, 228, 232))
    else:
        W, H = 1024, 368
        im = Image.new('RGB', (W, H), (6, 8, 12)); d = ImageDraw.Draw(im)
        f = ImageFont.truetype(FONT, 54); f2 = ImageFont.truetype(FONT, 26)
        for cx, lab in ((210, '0'), (W - 210, 'P')):
            d.ellipse([cx - 150, 34, cx + 150, 334], outline=(120, 135, 150), width=6)
            for k in range(11):
                a = math.radians(225 - k * 27); r0, r1 = 126, 146
                d.line([(cx + r0 * math.cos(a), 184 - r0 * math.sin(a)), (cx + r1 * math.cos(a), 184 - r1 * math.sin(a))], fill=(220, 225, 230), width=4)
            w = d.textlength(lab, font=f); d.text((cx - w / 2, 150), lab, font=f, fill=(235, 238, 240))
        d.line([(210, 184), (118, 262)], fill=(230, 60, 40), width=6)
        d.rounded_rectangle([400, 70, W - 400, 300], 16, outline=(50, 110, 190), width=4)
        d.text((430, 96), 'READY', font=f2, fill=(90, 210, 130)); d.text((430, 150), '26.0 km/L', font=f2, fill=(220, 225, 230))
        d.text((430, 204), '826 km', font=f2, fill=(220, 225, 230))
    im.save(path)


# ----------------------------------------------------------------------------- source materials
EXTRA = {'screen_centre': ((0.02, 0.03, 0.04), 0.0, 0.12, {}), 'screen_cluster': ((0.01, 0.012, 0.016), 0.0, 0.12, {})}
bl.MATS.update(EXTRA)


def tex_node(m, path, uv='src'):
    nt = m.node_tree
    img = bpy.data.images.load(path)
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = img
    u = nt.nodes.new('ShaderNodeUVMap'); u.uv_map = uv
    nt.links.new(u.outputs[0], t.inputs[0])
    nt.links.new(t.outputs[0], nt.nodes['Principled BSDF'].inputs['Base Color'])


def bump_noise(m, scale, strength, dist=0.001, detail=2.0):
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = strength; bp.inputs['Distance'].default_value = dist
    nt.links.new(tc.outputs['Object'], n.inputs['Vector']); nt.links.new(n.outputs[0], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])


def tyre_bump(m):
    """tread sipes and sidewall ribs as a procedural height field in the wheel's object space (axle = Z)"""
    nt = m.node_tree; b = nt.nodes['Principled BSDF']; N = nt.nodes.new; Lk = nt.links.new
    tc = N('ShaderNodeTexCoord'); sp = N('ShaderNodeSeparateXYZ'); Lk(tc.outputs['Object'], sp.inputs[0])
    def math_(op, a, b_=None, v=None):
        n = N('ShaderNodeMath'); n.operation = op
        for i, s in enumerate((a, b_)):
            if s is None: continue
            if isinstance(s, (int, float)): n.inputs[i].default_value = s
            else: Lk(s, n.inputs[i])
        return n.outputs[0]
    ang = math_('ARCTAN2', sp.outputs['Y'], sp.outputs['X'])
    r = math_('SQRT', math_('ADD', math_('MULTIPLY', sp.outputs['X'], sp.outputs['X']), math_('MULTIPLY', sp.outputs['Y'], sp.outputs['Y'])))
    az = math_('ABSOLUTE', sp.outputs['Z'])
    # tread: 64 slanted sipes
    u = math_('ADD', math_('MULTIPLY', ang, 64 / (2 * math.pi)), math_('MULTIPLY', az, 9.0))
    sip = math_('LESS_THAN', math_('FRACT', u), 0.22)
    tread = math_('MULTIPLY', sip, math_('GREATER_THAN', r, surf.WHEEL_R - 0.012))
    # sidewall: concentric ribs + radial ticks near the shoulder
    rib = math_('GREATER_THAN', math_('SINE', math_('MULTIPLY', r, 520.0)), 0.55)
    band = math_('MULTIPLY', math_('GREATER_THAN', r, 0.262), math_('LESS_THAN', r, 0.292))
    side = math_('MULTIPLY', math_('MULTIPLY', rib, band), 0.5)
    hgt = math_('SUBTRACT', side, tread)
    bp = N('ShaderNodeBump'); bp.inputs['Strength'].default_value = 1.0; bp.inputs['Distance'].default_value = 0.004
    Lk(hgt, bp.inputs['Height']); Lk(bp.outputs[0], b.inputs['Normal'])


def source_material(key):
    name = bl.GLASS_NAMES.get(key, 'src_' + key)
    if bpy.data.materials.get(name):
        return bpy.data.materials[name]
    m = bl.get_mat(key)
    if key == 'plate': tex_node(m, os.path.join(TEX, 'plate.png'))
    elif key == 'screen_centre': tex_node(m, os.path.join(TEX, 'screen_centre.png'))
    elif key == 'screen_cluster': tex_node(m, os.path.join(TEX, 'screen_cluster.png'))
    elif key == 'tyre': tyre_bump(m)
    elif key in ('leather', 'leather2'): bump_noise(m, 420.0, 0.35, 0.0006)
    elif key in ('carpet', 'headliner'): bump_noise(m, 1500.0, 0.5, 0.0008)
    elif key in ('int_soft', 'pillar_trim'): bump_noise(m, 900.0, 0.25, 0.0005)
    return m


bl.get_mat_plain = bl.get_mat


# ----------------------------------------------------------------------------- mesh helpers
def arrays(parts):
    Vs, Ns, Ts, Ks, UVs, Tag = [], [], [], [], [], []; off = 0
    for p in parts:
        if len(p.T) == 0: continue
        Vs.append(p.V); Ns.append(p.N); Ts.append(p.T + off); off += len(p.V)
        Ks += [p.mat] * len(p.T); Tag += [getattr(p, 'tag', '')] * len(p.T)
        UVs.append(p.uv if p.uv is not None else np.zeros((len(p.V), 2)))
    return dict(V=np.concatenate(Vs), N=np.concatenate(Ns), T=np.concatenate(Ts), K=np.array(Ks), UV=np.concatenate(UVs), tag=np.array(Tag))


def make_object(name, V, N, T, loop_uv, mat_idx, mats, src_uv=None):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', np.ascontiguousarray(V, np.float32).ravel())
    me.loops.add(len(T) * 3); me.loops.foreach_set('vertex_index', np.ascontiguousarray(T, np.int32).ravel())
    me.polygons.add(len(T))
    me.polygons.foreach_set('loop_start', np.arange(len(T), dtype=np.int32) * 3)
    me.polygons.foreach_set('loop_total', np.full(len(T), 3, np.int32))
    me.polygons.foreach_set('material_index', np.ascontiguousarray(mat_idx, np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(T), bool))
    me.update(calc_edges=True)
    if src_uv is not None:
        me.uv_layers.new(name='src').data.foreach_set('uv', np.ascontiguousarray(src_uv[T.ravel()], np.float32).ravel())
    if loop_uv is not None:
        me.uv_layers.new(name='atlas').data.foreach_set('uv', np.ascontiguousarray(loop_uv, np.float32).ravel())
    nn = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    me.normals_split_custom_set_from_vertices(nn.tolist())
    for m in mats: me.materials.append(m)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


def bake_object(name, A):
    keys = list(dict.fromkeys(A['K'].tolist()))
    idx = np.array([keys.index(k) for k in A['K']])
    return make_object(name, A['V'], A['N'], A['T'], None, idx, [source_material(k) for k in keys], A['UV'])


def unwrap(ob, A, tiles=()):
    """smart-project atlas in the lower part of the square; `tiles` = [(face mask, (u0, v0, u1, v1))] keep their
    source UVs inside a reserved rectangle (number plates, screens)"""
    me = ob.data
    for o in bpy.context.scene.objects: o.select_set(False)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    at = me.uv_layers.new(name='atlas'); me.uv_layers.active = at; at.active_render = True
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0015, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.zeros(len(me.loops) * 2, np.float32); me.uv_layers['atlas'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    lo, hi = uv.min(0), uv.max(0); uv = (uv - lo) / np.maximum(hi - lo, 1e-9)
    vmax = 0.845 if tiles else 0.998
    uv = 0.001 + uv * [0.998, vmax - 0.001]
    src = A['UV'][A['T'].ravel()]
    for mask, (u0, v0, u1, v1) in tiles:
        lm = np.repeat(mask, 3)
        uv[lm] = np.array([u0, v0]) + np.clip(src[lm], 0, 1) * [u1 - u0, v1 - v0]
    me.uv_layers['atlas'].data.foreach_set('uv', uv.astype(np.float32).ravel())
    return uv


def new_image(name, size, srgb, color=(0, 0, 0, 1)):
    img = bpy.data.images.new(name, size, size, alpha=False)
    img.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'
    img.generated_color = color
    return img


def set_bake_target(ob, img):
    for m in ob.data.materials:
        nt = m.node_tree
        n = nt.nodes.get('BAKE') or nt.nodes.new('ShaderNodeTexImage'); n.name = 'BAKE'
        u = nt.nodes.get('BAKE_UV') or nt.nodes.new('ShaderNodeUVMap'); u.name = 'BAKE_UV'; u.uv_map = 'atlas'
        nt.links.new(u.outputs[0], n.inputs[0])
        n.image = img; nt.nodes.active = n
        for x in nt.nodes: x.select = False
        n.select = True


def emit_mode(ob, mode):
    """mode: 'color' | 'rm' | None (restore)"""
    for m in ob.data.materials:
        nt = m.node_tree; b = nt.nodes['Principled BSDF']; out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
        if mode is None:
            nt.links.new(b.outputs[0], out.inputs[0]); continue
        e = nt.nodes.get('EMIT') or nt.nodes.new('ShaderNodeEmission'); e.name = 'EMIT'
        for l in list(e.inputs[0].links): nt.links.remove(l)
        if mode == 'color':
            s = b.inputs['Base Color']
            if s.links: nt.links.new(s.links[0].from_socket, e.inputs[0])
            else: e.inputs[0].default_value = s.default_value
        else:
            e.inputs[0].default_value = (1.0, b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value, 1.0)
        nt.links.new(e.outputs[0], out.inputs[0])


def bake(ob, img, kind, samples=1, margin=6):
    sc = bpy.context.scene
    for o in sc.objects: o.select_set(False)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    set_bake_target(ob, img)
    sc.cycles.samples = samples
    sc.render.bake.margin = margin; sc.render.bake.use_clear = True; sc.render.bake.target = 'IMAGE_TEXTURES'
    if kind in ('color', 'rm'):
        emit_mode(ob, kind); bpy.ops.object.bake(type='EMIT'); emit_mode(ob, None)
    elif kind == 'normal':
        sc.render.bake.normal_space = 'TANGENT'; bpy.ops.object.bake(type='NORMAL')
    elif kind == 'ao':
        bpy.ops.object.bake(type='AO')
    log('baked', ob.name, kind, img.size[0])


def px(img):
    a = np.zeros(img.size[0] * img.size[1] * 4, np.float32); img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def save_px(img, a, path):
    img.pixels.foreach_set(np.ascontiguousarray(a, np.float32).ravel()); img.update()
    img.filepath_raw = path; img.file_format = 'PNG'; img.save()


def occlusion_group():
    g = bpy.data.node_groups.get('glTF Material Output')
    if g: return g
    g = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    g.nodes.new('NodeGroupInput')
    return g


def final_material(name, base, orm, nrm):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = 'atlas'
    def tex(img):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img; nt.links.new(uv.outputs[0], t.inputs[0]); return t
    tb = tex(base); nt.links.new(tb.outputs[0], b.inputs['Base Color'])
    to = tex(orm); sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(to.outputs[0], sep.inputs[0])
    nt.links.new(sep.outputs[1], b.inputs['Roughness']); nt.links.new(sep.outputs[2], b.inputs['Metallic'])
    g = nt.nodes.new('ShaderNodeGroup'); g.node_tree = occlusion_group(); nt.links.new(sep.outputs[0], g.inputs[0])
    tn = tex(nrm); nm = nt.nodes.new('ShaderNodeNormalMap'); nm.uv_map = 'atlas'
    nt.links.new(tn.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], b.inputs['Normal'])
    m.use_backface_culling = False
    return m


def main():
    size = opt('--size', 2048); ao_s = opt('--ao', 16)
    plate_image(os.path.join(TEX, 'plate.png'))
    screen_image(os.path.join(TEX, 'screen_centre.png'), 'centre'); screen_image(os.path.join(TEX, 'screen_cluster.png'), 'cluster')
    # ---------------- geometry
    sk = body.Skin(); sparts = sk.build(); log('skin', len(sparts))
    ex = exterior.Exterior(sk); eparts = ex.build(); log('exterior', len(eparts))
    it = interior.Interior(sk); iparts = it.build(); log('interior', len(iparts))
    wparts = wheel.build()
    ax = np.array([math.cos(math.radians(interior.SW_TILT)), 0.0, math.sin(math.radians(interior.SW_TILT))])
    RS = frame_from(ax, (0, 1, 0)); SWC = interior.SW_C
    stp = []
    for p in it.steering:
        q = xform(p, R=RS, t=SWC); q.tag = 'steer'; stp.append(q)
    ext = sparts + eparts
    G = {'Body': [p for p in ext if p.node == 'Body'],
         'DetA': [p for p in ext if p.node == 'Details' and p.mat != 'mirror'] + stp,
         'DetB': [p for p in iparts if p.mat != 'mirror'],
         'Wheel': wparts}
    mirrors = [p for p in ext + iparts if p.mat == 'mirror']
    glass = [p for p in ext + iparts if p.node == 'Glass']
    sc = bl.reset()
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 2
    sc.cycles.use_denoising = False
    w = bpy.data.worlds.new('W'); sc.world = w
    try: w.light_settings.distance = 0.35
    except Exception: pass
    A = {k: arrays(v) for k, v in G.items()}
    obs = {k: bake_object('bake_' + k, A[k]) for k in G}
    obs['Wheel'].location = (60, 0, 0)          # away from the car while baking
    # ---------------- atlases
    tiles = {'Body': [], 'Wheel': [],
             'DetA': [(A['DetA']['K'] == 'plate', None)],
             'DetB': [(A['DetB']['K'] == 'screen_centre', (0.01, 0.855, 0.24, 0.995)), (A['DetB']['K'] == 'screen_cluster', (0.26, 0.86, 0.62, 0.99))]}
    # the two plates share the source picture but get their own tiles
    pm = A['DetA']['K'] == 'plate'; fidx = np.flatnonzero(pm)
    cx = A['DetA']['V'][A['DetA']['T'][fidx]].mean(1)[:, 0]
    front = np.zeros(len(pm), bool); front[fidx[cx < 2.5]] = True
    rear = np.zeros(len(pm), bool); rear[fidx[cx >= 2.5]] = True
    tiles['DetA'] = [(front, (0.01, 0.855, 0.29, 0.995)), (rear, (0.31, 0.855, 0.59, 0.995))]
    UV = {}
    for k in G:
        UV[k] = unwrap(obs[k], A[k], tiles[k]); log('unwrapped', k, len(A[k]['T']))
    # ---------------- bakes
    tsize = {'Body': size, 'DetA': size, 'DetB': size, 'Wheel': min(size, 1024)}
    names = {'Body': 'Paint', 'DetA': 'Details', 'DetB': 'Details2', 'Wheel': 'Wheels'}
    final = {}
    for k in G:
        s = tsize[k]; ob = obs[k]
        ibase = new_image(names[k] + '_BaseColor', s, True); bake(ob, ibase, 'color')
        iorm = new_image(names[k] + '_ORM', s, False); bake(ob, iorm, 'rm')
        iao = new_image(names[k] + '_AO', s, False, (1, 1, 1, 1)); bake(ob, iao, 'ao', samples=ao_s, margin=8)
        ns = s if k in ('DetB', 'Wheel') else 1024
        inr = new_image(names[k] + '_Normal', ns, False, (0.5, 0.5, 1, 1))
        if k in ('DetB', 'Wheel'):
            bake(ob, inr, 'normal')
        ao = px(iao)[..., 0]
        # light blur to hide sampling noise
        a2 = ao.copy()
        for sh in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            a2 += np.roll(ao, sh, (0, 1))
        ao = np.clip(a2 / 5.0, 0, 1)
        if k != 'Wheel':
            ao = np.clip(ao * 1.15, 0, 1)
        strength = {'Body': 0.55, 'DetA': 0.5, 'DetB': 0.35, 'Wheel': 0.5}[k]
        b = px(ibase); b[..., :3] *= (1 - strength * (1 - ao[..., None]) ** 1.0) ** 0.6
        if k == 'Body':
            b[..., :3] = np.clip(b[..., :3], 0, 1)
        save_px(ibase, b, os.path.join(TEX, names[k] + '_BaseColor.png'))
        o = px(iorm); o[..., 0] = 0.25 + 0.75 * ao if k == 'DetB' else ao
        save_px(iorm, o, os.path.join(TEX, names[k] + '_ORM.png'))
        save_px(inr, px(inr), os.path.join(TEX, names[k] + '_Normal.png'))
        final[k] = final_material('M_' + names[k], ibase, iorm, inr)
        log('textures', k)
    # ---------------- final objects
    for o in list(obs.values()): bpy.data.objects.remove(o)
    root = bpy.data.objects.new('Minivan_Game', None); sc.collection.objects.link(root)
    root.rotation_euler = (0, 0, math.radians(90))
    off = (-L / 2, 0.0, 0.0)
    def child(ob, loc=off, rot=None):
        ob.parent = root; ob.location = loc
        if rot is not None: ob.rotation_euler = rot
        return ob
    a = A['Body']
    child(make_object('Body', a['V'], a['N'], a['T'], UV['Body'], np.zeros(len(a['T']), int), [final['Body']]))
    # Details = exterior details (M_Details) + interior (M_Details2) + mirror faces (M_mirror)
    a = A['DetA']; keep = a['tag'] != 'steer'; b_ = A['DetB']; mA = arrays(mirrors)
    nA, nB = len(a['V']), len(b_['V'])
    V = np.concatenate([a['V'], b_['V'], mA['V']]); N = np.concatenate([a['N'], b_['N'], mA['N']])
    T = np.concatenate([a['T'][keep], b_['T'] + nA, mA['T'] + nA + nB])
    luv = np.concatenate([UV['DetA'][np.repeat(keep, 3)], UV['DetB'], np.full((len(mA['T']) * 3, 2), 0.5)])
    mi = np.concatenate([np.zeros(keep.sum(), int), np.ones(len(b_['T']), int), np.full(len(mA['T']), 2)])
    used = np.unique(T); remap = np.full(len(V), -1); remap[used] = np.arange(len(used))
    child(make_object('Details', V[used], N[used], remap[T], luv, mi, [final['DetA'], final['DetB'], bl.get_mat('mirror')]))
    # Steering: own node, origin at the hub, local +Z (glTF +Y) along the column towards the driver
    st = ~keep; Ts = a['T'][st]; used = np.unique(Ts); remap = np.full(nA, -1); remap[used] = np.arange(len(used))
    Vs = (a['V'][used] - SWC) @ RS; Ns = a['N'][used] @ RS
    so = make_object('Steering', Vs, Ns, remap[Ts], UV['DetA'][np.repeat(st, 3)], np.zeros(len(Ts), int), [final['DetA']])
    so.parent = root; so.matrix_parent_inverse = Matrix.Identity(4)
    M = Matrix.Identity(4)
    for i in range(3):
        for j in range(3): M[i][j] = RS[i, j]
        M[i][3] = SWC[i] + off[i]
    so.matrix_local = M
    # Glass
    g = arrays(glass); keys = list(dict.fromkeys(g['K'].tolist()))
    child(make_object('Glass', g['V'], g['N'], g['T'], np.full((len(g['T']) * 3, 2), 0.5), np.array([keys.index(k) for k in g['K']]), [bl.get_mat(k) for k in keys]))
    # wheels: one shared mesh
    a = A['Wheel']
    w0 = make_object('Wheel', a['V'], a['N'], a['T'], UV['Wheel'], np.zeros(len(a['T']), int), [final['Wheel']])
    wm = w0.data; bpy.data.objects.remove(w0)
    for nm, x, tr, sg in (('Wheel_FL', surf.XF, surf.TRACK_F, -1), ('Wheel_FR', surf.XF, surf.TRACK_F, 1), ('Wheel_RL', surf.XR, surf.TRACK_R, -1), ('Wheel_RR', surf.XR, surf.TRACK_R, 1)):
        o = bpy.data.objects.new(nm, wm); sc.collection.objects.link(o)
        child(o, (x - L / 2, sg * tr / 2, surf.WHEEL_R), (math.radians(-90 * sg), 0, 0))
    for m in bpy.data.materials:
        m.use_backface_culling = False
    bpy.context.view_layer.update()
    out = os.path.join(ROOT, 'out', 'minivan.glb')
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_yup=True, export_apply=False, export_tangents=False, export_normals=True,
                              export_texcoords=True, export_materials='EXPORT', export_image_format='JPEG', export_jpeg_quality=90,
                              export_cameras=False, export_lights=False, export_animations=False, export_skins=False, export_extras=False,
                              export_morph=False, use_selection=False)
    log('exported', out, round(os.path.getsize(out) / 1e6, 2), 'MB')
    # facts for the report
    import json
    M90 = lambda p: [round(float(-p[1]), 4), round(float(p[2]), 4), round(float(L / 2 - p[0]), 4)]      # model frame -> glTF world
    info = {'lens': [(m, n, M90(c)) for m, n, c in ex.lens], 'eye': M90(interior.EYE), 'steering_hub': M90(SWC),
            'steering_axis': M90(ax + np.array([L / 2, 0, 0])), 'mirror_R': M90(ex.mirror_c), 'rvm': M90(it.rvm[0])}
    json.dump(info, open(os.path.join(ROOT, 'work', 'facts.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
