"""Blender helpers: mesh creation in car coordinates, scene / camera / render set-up."""
import bpy, numpy as np, math
from mathutils import Vector, Matrix


def to_bl(P):
    P = np.asarray(P, float)
    return np.stack([P[..., 1], -P[..., 0], P[..., 2]], -1)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    return sc


def make_mesh(name, P, F, N=None, mat=None, smooth=True, coll=None):
    me = bpy.data.meshes.new(name)
    P = np.asarray(P, float); F = np.asarray(F, int)
    me.vertices.add(len(P)); me.vertices.foreach_set('co', to_bl(P).astype(np.float32).ravel())
    me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.ravel().astype(np.int32))
    me.polygons.add(len(F))
    me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype=np.int32))
    me.polygons.foreach_set('loop_total', np.full(len(F), 3, dtype=np.int32))
    me.update(calc_edges=True)
    if smooth: me.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
    if N is not None:
        me.normals_split_custom_set_from_vertices(to_bl(N).astype(np.float32).tolist())
    ob = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(ob)
    if mat is not None: me.materials.append(mat)
    return ob


def simple_mat(name, col, rough=0.5, metal=0.0, alpha=1.0, coat=0.0, emit=None):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if coat: b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = 0.03
    if alpha < 1:
        b.inputs['Alpha'].default_value = alpha
        try: m.surface_render_method = 'BLENDED'
        except Exception: pass
    if emit is not None:
        b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = 1.0
    return m


def setup_render(sc, w=960, h=540, samples=40):
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.max_bounces = 6; sc.cycles.transparent_max_bounces = 12
    sc.cycles.glossy_bounces = 4; sc.cycles.transmission_bounces = 6
    sc.render.threads_mode = 'FIXED'; sc.render.threads = 2
    sc.render.resolution_x = w; sc.render.resolution_y = h; sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 90
    sc.view_settings.view_transform = 'Filmic' if 'Filmic' in [i.identifier for i in type(sc.view_settings).bl_rna.properties['view_transform'].enum_items] else 'AgX'
    try: sc.view_settings.look = 'None'
    except Exception: pass


def studio_world(sc, strength=1.0, sun=3.0):
    w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld'); bg = nt.nodes.new('ShaderNodeBackground')
    sky = nt.nodes.new('ShaderNodeTexSky')
    try:
        sky.sky_type = 'NISHITA'
    except Exception:
        pass
    try:
        sky.sun_elevation = math.radians(38); sky.sun_rotation = math.radians(200); sky.sun_intensity = 0.25
    except Exception:
        pass
    nt.links.new(sky.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = strength * 0.25
    nt.links.new(bg.outputs[0], out.inputs[0])
    # ground
    me = bpy.data.meshes.new('ground'); s = 40
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new('ground', me); sc.collection.objects.link(g)
    me.materials.append(simple_mat('ground_mat', (0.32, 0.32, 0.33), 0.85))
    return g


def camera(sc, name, loc, target, lens=50, ortho=None):
    cam = bpy.data.cameras.new(name); ob = bpy.data.objects.new(name, cam); sc.collection.objects.link(ob)
    ob.location = Vector(loc)
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    if ortho: cam.type = 'ORTHO'; cam.ortho_scale = ortho
    else: cam.lens = lens
    cam.clip_start = 0.02; cam.clip_end = 200
    return ob


def car_cam(sc, name, eye, target, lens=50, ortho=None):
    """eye/target in car coordinates."""
    e = to_bl(np.array(eye, float)); t = to_bl(np.array(target, float))
    return camera(sc, name, tuple(e), tuple(t), lens, ortho)


CAMS = {
    'front34': ((4.6, 3.0, 1.35), (0.0, 0, 0.80), 45, None),
    'rear34': ((-4.6, 3.0, 1.45), (0.0, 0, 0.80), 45, None),
    'side': ((0, 30, 0.89), (0, 0, 0.89), None, 3.9),
    'top': ((0, 0, 30), (0, 0, 0), None, 6.6),
    'front': ((30, 0, 0.89), (0, 0, 0.89), None, 3.5),
    'rear': ((-30, 0, 0.89), (0, 0, 0.89), None, 3.5),
    'wheel': ((2.05, 2.05, 0.50), (1.2575, 0.7, 0.30), 60, None),
    'lamps_front': ((3.1, 1.45, 1.15), (1.62, 0.45, 0.85), 60, None),
    'lamps_rear': ((-3.1, 1.6, 1.25), (-1.62, 0.45, 0.95), 60, None),
    'low_f': ((4.2, -2.4, 0.55), (0.3, 0, 0.7), 45, None),
    'high_r': ((-3.8, 2.6, 3.0), (-0.3, 0, 0.7), 45, None),
}


def render(sc, cam, path):
    sc.camera = cam
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
