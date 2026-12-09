# truck_l — heavy-duty cab-over, wing-body 6x2 (Isuzu Giga style, 2015-on face), RHD

Deliverable: `out/truck_l.glb` (11.55 MB, glTF 2.0 binary, generator Khronos glTF Blender I/O, Blender 5.3.1 bpy).
Rebuild: `venv/bin/python build/build.py --export --size 2048 --ao 24`, then `venv/bin/python build/verify.py` (checks + the eight previews in `renders/`).

## Final dimensions (measured on the exported GLB)
- Length 11.950 m (z −5.975 … +5.975), height 3.750 m (box roof; deflector top 3.726), lowest point y = +0.0001.
- Width without mirrors 2.490 m (Body 2.490, box/chassis 2.490, front hubs 2.486); with mirrors 3.270 m.
- Front bumper face at z = +5.975. Axles 1.400 / 7.940 / 9.260 m behind it. Front track 2.050, rear track 1.860 to the twin centre, twin spacing 0.310.

## Nodes (root `Truck_L`, identity transform, 14 direct children, no deeper children)
| node | mesh | triangles | materials |
|---|---|---|---|
| Body | Body | 14 744 | M_Paint |
| Details | Details | 57 301 | M_Details, M_Details2, M_mirror |
| Glass | Glass | 1 955 | M_glass_clear, M_glass_window, M_lens_clear, M_lens_amber, M_lens_red |
| Steering | Steering | 1 048 | M_Details |
| Wheel_FL, Wheel_FR, Wheel_RL_inner, Wheel_RR_inner, Wheel_R2L_inner, Wheel_R2R_inner | Wheel_Front | 8 564 each | M_Wheels |
| Wheel_RL_outer, Wheel_RR_outer, Wheel_R2L_outer, Wheel_R2R_outer | Wheel_Rear | 8 276 each | M_Wheels |

Body + Details + Glass + Steering = 75 048 triangles (budget 200 000). Two wheel meshes, both under 12 000.
All primitives: POSITION, NORMAL, TANGENT, TEXCOORD_0, indexed triangles, UVs inside [0,1]. No skins, animations, cameras, lights or extensions.

## Wheels (glTF metres; radius 0.500, tyre width 0.275 measured on the tread shoulder; local +Y points outwards on all ten)
| node | centre (x, y, z) |
|---|---|
| Wheel_FL / FR | (±1.025, 0.500, +4.575) |
| Wheel_RL_inner / RR_inner | (±0.775, 0.500, −1.965) |
| Wheel_RL_outer / RR_outer | (±1.085, 0.500, −1.965) |
| Wheel_R2L_inner / R2R_inner | (±0.775, 0.500, −3.285) |
| Wheel_R2L_outer / R2R_outer | (±1.085, 0.500, −3.285) |

Left is +x. Inner twins use the front mesh (disc outboard, drum inboard), outer twins the deep-dish rear mesh.

## Steering
Origin (−0.520, 1.975, +5.070), local +Y = (0, 0.891, −0.454): along the column, 27° from vertical, towards the driver. Rim radius 0.245.

## Driver's eye point (assumed)
(−0.520, 2.460, +4.675) — right-hand seat, 1.30 m behind the bumper face. `renders/interior.jpg` is taken from exactly this point.

## Lens positions by material (island centroids, x, y, z)
- M_lens_clear: headlamp projector / LED module / DRL (±1.081, 0.728, 5.912), (±1.067, 0.732, 5.914), (±0.953, 0.812, 5.905); reversing lamps (±0.800, 0.905, −5.943).
- M_lens_amber: front turn (±1.073, 0.549, 5.920); door side repeaters (±1.222, 1.302, 5.548); side turn lamps under the box (±1.231, 0.985, +0.925) and (±1.231, 0.985, −4.975); rear turn (±1.060, 0.905, −5.943). Left and right are always separate islands.
- M_lens_red: tail/stop (±0.930, 0.905, −5.943), rear only.
- M_glass_clear: windscreen; headlamp covers (±1.011, 0.788, 5.926); fog lamp covers (±0.933, 0.548, 5.931).
- M_glass_window: two door windows and the lower safety window in the left (passenger) door.
- M_mirror (in Details): right door mirror (−1.522, 2.635, 5.658), left door mirror (+1.521, 2.635, 5.658), interior mirror (0.000, 2.640, 5.374).

## Textures (embedded JPEG, all 2048²)
Body_BaseColor / Body_ORM / Body_Normal, Details_*, Details2_*, Wheels_* (12 images). ORM is wired as both occlusion and metallicRoughness.
M_Paint base colour is neutral white: linear mean 0.911, minimum 0.855 at the Body vertices; roughness mean 0.39, metallic 0.
Mean texel density: Body 295 px/m, Details 153, Details2 63, Wheels 119.
Number plates front and rear: 「わかば 500 / あ 20-26」, IPA Gothic.

## Checks actually run on the exported GLB (`build/verify.py`, 0 failures; log in `tmp/verify.txt`)
Container/version; no skins/animations/cameras/extensions; one root with exactly the 14 expected children and no grandchildren; attributes and index buffers; finite data and unit normals; UV range; material assignment per node; BLEND on the five glass materials; ORM sharing; M_mirror values; image sizes; M_Paint colour/roughness sampled from the embedded textures; length/height/width/origin/ground contact; each wheel's position, radius, width, outward axis and ground contact; steering origin and axis; lens islands (red only at the rear, amber split left/right). `glbinfo.py` was also run. The GLB was re-imported into an empty scene and the eight previews rendered from it: `renders/front34.jpg rear34.jpg side.jpg top.jpg wheel.jpg lamps_front.jpg lamps_rear.jpg interior.jpg`. I looked at front34, lamps_rear and interior of the final export; side, top, wheel, lamps_front and rear34 of the final 2048 export were rendered but I only viewed them from the preceding 1024 export.

## Known flaws and deviations
- The Blender exporter printed "Mesh Details is not valid, and may be exported wrongly" on the final export. All checks on the file pass and the renders show no damage, but I did not find the cause.
- Only about 75 k of the 200 k triangle budget is used. The box has no rivets, the cab has few panel-gap details, and the planned further detail rounds were not done.
- The wheel atlas is badly packed (about 2 % UV fill), so wheel texture resolution is far below what 2048² could give.
- Interior is simple: blocky dashboard and door cards, gauges are a flat image that reads faintly in the final render, no emissive instruments. The interior preview uses a raised exposure (+0.9) because the cabin is lit only through the windows.
- Cabin closure (no daylight through floor, roof, firewall) was not tested separately; it is judged only from the interior render.
- Headlamp reflectors and the clear reversing lens use a noisy facet bump.
- Marker lamps and reflectors are opaque Details (not lens materials) so they are not treated as blinking lamps. The wide-angle sub mirrors and the kerb mirror are chrome in Details, not M_mirror.
- The bumper centre section is metallic steel-grey in Details; only the corners are painted Body.
- Front hub protrusion was shortened to 68 mm beyond the mounting face to stay inside the 2.49 m width.
- The box rear frame is at 11.89 m so that the door hardware ends at 11.95 m.
- Shape comes from eleven AI-generated reference sheets (in `ref/`), not from manufacturer drawings; the deflector sculpt and grille bar proportions were not re-compared against them after the last changes. No badges or lettering.
- All materials are doubleSided. TANGENT is exported.
