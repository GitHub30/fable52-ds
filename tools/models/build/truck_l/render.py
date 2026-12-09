"""Preview rendering (Cycles CPU, 2 threads, 960x540, <=48 samples)."""
import bpy, math, os
from mathutils import Vector

EXPOSURE = {'interior': 0.9, 'interior2': 0.9, 'interior3': 0.9}     # the cabin is lit only through its windows
VIEWS = {
    'interior3': ((-0.52, -4.675, 2.46), (-1.6, -5.6, 2.25), 18),      # eye point, looking at the right door mirror
    # name: (camera location, look-at target, lens mm or ('ortho', scale))
    'front34':  ((6.5, -12.5, 3.0), (0.0, -1.5, 1.7), 40),
    'front34r': ((-6.5, -12.5, 3.0), (0.0, -1.5, 1.7), 40),
    'rear34':   ((6.8, 12.8, 3.2), (0.0, 1.5, 1.7), 40),
    'rear34r':  ((-6.8, 12.8, 3.2), (0.0, 1.5, 1.7), 40),
    'side':     ((30.0, 0.0, 1.9), (0.0, 0.0, 1.9), ('ortho', 12.8)),
    'side_r':   ((-30.0, 0.0, 1.9), (0.0, 0.0, 1.9), ('ortho', 12.8)),
    'front':    ((0.0, -30.0, 1.95), (0.0, 0.0, 1.95), ('ortho', 7.0)),
    'rear':     ((0.0, 30.0, 1.95), (0.0, 0.0, 1.95), ('ortho', 7.0)),
    'top':      ((0.0, 0.0, 30.0), (0.0, 0.0, 0.0), ('ortho', 12.8)),
    'cabside':  ((30.0, -4.75, 2.0), (0.0, -4.75, 2.0), ('ortho', 4.3)),
    'cabfront': ((2.4, -9.2, 1.25), (0.25, -5.9, 1.25), 45),
    'wheel':    ((3.6, -5.6, 0.75), (1.1, -4.5, 0.55), 55),
    'tandem':   ((6.0, 2.6, 1.0), (1.0, 2.6, 0.8), 50),
    'lamps_front': ((1.75, -7.3, 0.85), (0.95, -5.9, 0.72), 50),
    'lamps_rear': ((2.2, 8.2, 1.1), (0.75, 5.95, 0.95), 50),
    'interior': ((-0.52, -4.675, 2.46), (-0.30, -6.6, 2.02), 15),      # from the assumed driver's eye point
    'interior2': ((0.35, -4.2, 2.45), (-0.6, -5.6, 1.95), 18),
    'under':    ((4.5, -2.0, 0.35), (0.0, 0.5, 0.9), 28),
    'chassis_l': ((6.0, -1.0, 0.9), (1.0, -1.0, 0.8), 50),
    'chassis_r': ((-6.0, -1.0, 0.9), (-1.0, -1.0, 0.8), 50),
    'mirror':   ((2.6, -8.0, 2.9), (1.3, -5.7, 2.5), 60),
    'roof':     ((4.0, -10.0, 5.5), (0.0, -4.5, 3.0), 50),
    'rearhigh': ((3.0, 10.5, 2.2), (0.0, 5.9, 1.9), 35),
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
