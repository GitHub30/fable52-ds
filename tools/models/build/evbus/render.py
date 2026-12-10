"""Preview rendering (Cycles CPU, 2 threads, 960x540, <=48 samples)."""
import bpy, math, os
from mathutils import Vector

EXPOSURE = {'interior': 0.2, 'interior2': 0.2, 'interior3': 0.2, 'cabin_rear': 0.2, 'cabin_front': 0.2}
EYE = (-0.56, -3.495 + 1.12, 1.84)
VIEWS = {
    # name: (camera location, look-at target, lens mm or ('ortho', scale))
    'front34':  ((6.2, -9.6, 2.7), (0.0, -0.9, 1.45), 35),
    'front34r': ((-6.2, -9.6, 2.7), (0.0, -0.9, 1.45), 35),
    'rear34':   ((6.2, 9.6, 2.9), (0.0, 0.9, 1.45), 35),
    'rear34r':  ((-6.2, 9.6, 2.9), (0.0, 0.9, 1.45), 35),
    'side':     ((30.0, 0.0, 1.55), (0.0, 0.0, 1.55), ('ortho', 7.8)),
    'side_r':   ((-30.0, 0.0, 1.55), (0.0, 0.0, 1.55), ('ortho', 7.8)),
    'front':    ((0.0, -30.0, 1.6), (0.0, 0.0, 1.6), ('ortho', 5.8)),
    'rear':     ((0.0, 30.0, 1.6), (0.0, 0.0, 1.6), ('ortho', 5.8)),
    'top':      ((0.0, 0.0, 30.0), (0.0, 0.0, 0.0), ('ortho', 7.8)),
    'wheel':    ((2.9, -5.2, 0.75), (1.0, -2.63, 0.42), 50),
    'wheel_r':  ((3.0, 4.6, 0.75), (0.95, 2.13, 0.42), 50),
    'lamps_front': ((1.9, -5.6, 1.05), (0.55, -3.45, 0.78), 42),
    'lamps_front_r': ((-1.9, -5.6, 1.05), (-0.55, -3.45, 0.78), 42),
    'lamps_rear': ((-1.9, 5.8, 1.35), (-0.6, 3.45, 0.95), 42),
    'interior': (EYE, (-0.40, -4.4, 1.15), 18),
    'interior3': (EYE, (1.6, -3.9, 1.7), 20),
    'cabin_rear': ((0.15, -2.2, 1.70), (0.0, 3.4, 1.10), 16),
    'cabin_front': ((0.0, 2.6, 1.70), (-0.2, -3.5, 1.2), 16),
    'under':    ((4.0, -0.5, 0.22), (0.0, 0.8, 0.40), 24),
    'roof':     ((4.2, -7.5, 5.2), (0.0, -0.6, 2.7), 40),
    'mirror':   ((2.2, -5.9, 2.5), (1.15, -3.8, 2.05), 45),
    'door':     ((3.4, -0.6, 1.4), (1.1, -1.8, 1.3), 35),
    'photo_f34': ((4.4, -7.6, 1.55), (0.25, -1.2, 1.45), 32),
    'photo_r34': ((-4.6, 7.9, 1.55), (-0.4, 1.0, 1.35), 30),
}


def setup_world(scene, strength=1.0):
    w = bpy.data.worlds.new('W')
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes['Background']
    sky = nt.nodes.new('ShaderNodeTexSky')
    for st in ('MULTIPLE_SCATTERING', 'SINGLE_SCATTERING', 'HOSEK_WILKIE', 'PREETHAM'):
        try:
            sky.sky_type = st
            break
        except Exception:
            continue
    try:
        sky.sun_elevation = math.radians(38); sky.sun_rotation = math.radians(215)
        sky.sun_intensity = 0.25
    except Exception:
        pass
    nt.links.new(sky.outputs[0], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 0.22 * strength
    sun = bpy.data.lights.new('Sun', 'SUN'); sun.energy = 2.4 * strength; sun.angle = math.radians(3.0)
    so = bpy.data.objects.new('Sun', sun); scene.collection.objects.link(so)
    so.rotation_euler = (math.radians(52), 0.0, math.radians(-38))
    return so


def add_ground(scene):
    me = bpy.data.meshes.new('ground')
    s = 80.0
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new('env_ground', me); scene.collection.objects.link(ob)
    m = bpy.data.materials.new('env_ground'); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.22, 0.225, 0.23, 1)
    b.inputs['Roughness'].default_value = 0.85
    me.materials.append(m)
    return ob


def render_views(names, outdir, prefix='', samples=40, res=(960, 540), extra=None):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.render.threads_mode = 'FIXED'; scene.render.threads = 2
    scene.cycles.samples = min(samples, 48)
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6; scene.cycles.transparent_max_bounces = 12
    scene.cycles.glossy_bounces = 3; scene.cycles.transmission_bounces = 4
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'JPEG'; scene.render.image_settings.quality = 90
    scene.view_settings.view_transform = 'Filmic' if 'Filmic' in [i.identifier for i in type(scene.view_settings).bl_rna.properties['view_transform'].enum_items] else scene.view_settings.view_transform
    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = -0.9
    if scene.world is None or scene.world.name != 'W':
        setup_world(scene)
        add_ground(scene)
    cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); scene.collection.objects.link(co)
    scene.camera = co
    os.makedirs(outdir, exist_ok=True)
    V = dict(VIEWS)
    if extra:
        V.update(extra)
    for n in names:
        loc, tgt, lens = V[n]
        co.location = loc
        d = Vector(tgt) - Vector(loc)
        co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        if n == 'top':
            co.rotation_euler = (0.0, 0.0, 1.5707963)   # straight down, bus lying across the frame
        if isinstance(lens, tuple):
            cam.type = 'ORTHO'; cam.ortho_scale = lens[1]
        else:
            cam.type = 'PERSP'; cam.lens = lens
        cam.clip_start = 0.02; cam.clip_end = 300
        scene.view_settings.exposure = EXPOSURE.get(n, -0.9)
        scene.render.filepath = os.path.join(outdir, prefix + n + '.jpg')
        bpy.ops.render.render(write_still=True)
        print('rendered', scene.render.filepath, flush=True)
    bpy.data.objects.remove(co)
