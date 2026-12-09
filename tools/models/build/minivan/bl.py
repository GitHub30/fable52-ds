"""Blender-side helpers: parts -> mesh objects with custom normals, source materials, preview renders."""
import bpy, math, os
import numpy as np
from mathutils import Vector, Matrix

# source materials: name -> (base colour rgb, metallic, roughness, extra dict)
MATS = {
    'paint':        ((0.90, 0.90, 0.90), 0.0, 0.35, {}),
    'black_gloss':  ((0.012, 0.012, 0.014), 0.0, 0.12, {}),
    'black_plastic': ((0.025, 0.025, 0.027), 0.0, 0.55, {}),
    'black_matte':  ((0.012, 0.012, 0.012), 0.0, 0.85, {}),
    'rubber':       ((0.018, 0.018, 0.018), 0.0, 0.80, {}),
    'chrome':       ((0.86, 0.87, 0.88), 1.0, 0.08, {}),
    'satin':        ((0.62, 0.63, 0.64), 1.0, 0.30, {}),
    'dark_chrome':  ((0.20, 0.205, 0.21), 1.0, 0.22, {}),
    'grille_dark':  ((0.045, 0.047, 0.050), 0.6, 0.32, {}),
    'frit':         ((0.006, 0.006, 0.006), 0.0, 0.35, {}),
    'steel':        ((0.42, 0.43, 0.44), 1.0, 0.42, {}),
    'underbody':    ((0.030, 0.030, 0.032), 0.0, 0.90, {}),
    'reflector':    ((0.90, 0.90, 0.90), 1.0, 0.10, {}),
    'lamp_black':   ((0.020, 0.020, 0.022), 0.0, 0.30, {}),
    'red_refl':     ((0.55, 0.02, 0.02), 0.0, 0.25, {}),
    'red_inner':    ((0.45, 0.015, 0.012), 0.3, 0.30, {}),
    'amber_inner':  ((0.80, 0.35, 0.03), 0.3, 0.30, {}),
    'plate':        ((0.92, 0.92, 0.90), 0.0, 0.45, {}),
    'leather':      ((0.070, 0.066, 0.062), 0.0, 0.55, {}),
    'leather2':     ((0.105, 0.098, 0.090), 0.0, 0.50, {}),
    'int_plastic':  ((0.060, 0.060, 0.064), 0.0, 0.62, {}),
    'int_soft':     ((0.075, 0.074, 0.076), 0.0, 0.75, {}),
    'carpet':       ((0.040, 0.040, 0.042), 0.0, 0.95, {}),
    'headliner':    ((0.50, 0.49, 0.47), 0.0, 0.92, {}),
    'pillar_trim':  ((0.42, 0.41, 0.39), 0.0, 0.80, {}),
    'wood':         ((0.16, 0.085, 0.045), 0.0, 0.35, {}),
    'bronze':       ((0.55, 0.36, 0.22), 1.0, 0.30, {}),
    'screen':       ((0.01, 0.012, 0.016), 0.0, 0.10, {}),
    'piano':        ((0.010, 0.010, 0.012), 0.0, 0.08, {}),
    'seatbelt':     ((0.03, 0.03, 0.03), 0.0, 0.7, {}),
    'mirror':       ((0.9, 0.9, 0.9), 1.0, 0.05, {}),
    # glass / lenses (alpha blended, exported untextured)
    'glass_window': ((0.015, 0.022, 0.020), 0.0, 0.02, {'alpha': 0.62}),
    'glass_clear':  ((0.25, 0.27, 0.28), 0.0, 0.02, {'alpha': 0.10}),
    'lens_red':     ((0.55, 0.008, 0.006), 0.0, 0.06, {'alpha': 0.55}),
    'lens_amber':   ((0.95, 0.35, 0.02), 0.0, 0.08, {'alpha': 0.60}),
    'lens_clear':   ((0.50, 0.52, 0.53), 0.0, 0.10, {'alpha': 0.25}),
    # wheel
    'tyre':         ((0.020, 0.020, 0.020), 0.0, 0.85, {}),
    'rim_face':     ((0.72, 0.73, 0.74), 1.0, 0.18, {}),
    'rim_dark':     ((0.075, 0.078, 0.082), 0.85, 0.30, {}),
    'disc':         ((0.38, 0.38, 0.39), 1.0, 0.35, {}),
    'caliper':      ((0.50, 0.50, 0.51), 0.8, 0.45, {}),
}
GLASS_NAMES = {'glass_window': 'M_glass_window', 'glass_clear': 'M_glass_clear', 'lens_red': 'M_lens_red',
               'lens_amber': 'M_lens_amber', 'lens_clear': 'M_lens_clear', 'mirror': 'M_mirror'}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    return sc


def get_mat(key):
    name = GLASS_NAMES.get(key, 'src_' + key)
    m = bpy.data.materials.get(name)
    if m:
        return m
    col, metal, rough, ex = MATS[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    a = ex.get('alpha', 1.0)
    b.inputs['Base Color'].default_value = (*col, a)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    b.inputs['Alpha'].default_value = a
    if a < 1.0:
        try: m.surface_render_method = 'BLENDED'
        except Exception: pass
        try: m.blend_method = 'BLEND'
        except Exception: pass
    m.diffuse_color = (*col, a)
    m['src_key'] = key
    return m


def parts_to_object(name, parts, collection=None):
    """join parts into one mesh object; one material slot per source material; custom normals"""
    keys = []
    for p in parts:
        if p.mat not in keys: keys.append(p.mat)
    Vs, Ns, Ts, Ms, UVs = [], [], [], [], []; off = 0
    for p in parts:
        if len(p.T) == 0: continue
        Vs.append(p.V); Ns.append(p.N); Ts.append(p.T + off); off += len(p.V)
        Ms.append(np.full(len(p.T), keys.index(p.mat)))
        UVs.append(p.uv if p.uv is not None else np.zeros((len(p.V), 2)))
    V = np.concatenate(Vs); N = np.concatenate(Ns); T = np.concatenate(Ts); M = np.concatenate(Ms); UV = np.concatenate(UVs)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel())
    me.loops.add(len(T) * 3); me.loops.foreach_set('vertex_index', T.ravel())
    me.polygons.add(len(T))
    me.polygons.foreach_set('loop_start', np.arange(len(T)) * 3)
    me.polygons.foreach_set('loop_total', np.full(len(T), 3))
    me.polygons.foreach_set('material_index', M)
    me.polygons.foreach_set('use_smooth', np.ones(len(T), bool))
    me.update(calc_edges=True)
    uvl = me.uv_layers.new(name='src')
    uvl.data.foreach_set('uv', UV[T.ravel()].ravel())
    nn = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    me.normals_split_custom_set_from_vertices(nn.tolist())
    for k in keys:
        me.materials.append(get_mat(k))
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


def look_at(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def studio(sc, ground=True, size=(960, 540), samples=32):
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.render.threads_mode = 'FIXED'; sc.render.threads = 2
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 90
    sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes['Background']
    sky = nt.nodes.new('ShaderNodeTexSky')
    try:
        sky.sky_type = 'HOSEK_WILKIE'
    except Exception:
        pass
    try:
        sky.sun_direction = Vector((0.4, -0.5, 0.75)).normalized()
    except Exception:
        pass
    nt.links.new(sky.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 0.6
    sun = bpy.data.lights.new('Sun', 'SUN'); sun.energy = 3.0; sun.angle = math.radians(6)
    so = bpy.data.objects.new('Sun', sun); sc.collection.objects.link(so)
    so.rotation_euler = (math.radians(52), 0, math.radians(35))
    if ground:
        me = bpy.data.meshes.new('ground')
        s = 60
        me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
        g = bpy.data.objects.new('ground', me); sc.collection.objects.link(g)
        m = bpy.data.materials.new('ground'); m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (0.32, 0.32, 0.33, 1); b.inputs['Roughness'].default_value = 0.8
        me.materials.append(m)
    cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); sc.collection.objects.link(co); sc.camera = co
    return co


def render(sc, cam, loc, target, path, lens=50, ortho=None, size=None):
    cam.location = loc; look_at(cam, target)
    if ortho:
        cam.data.type = 'ORTHO'; cam.data.ortho_scale = ortho
    else:
        cam.data.type = 'PERSP'; cam.data.lens = lens
    cam.data.clip_start = 0.02; cam.data.clip_end = 200
    if size:
        sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
