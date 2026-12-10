// Blades of grass that sway in the wind, grown on the GPU around the camera.
//
// Where grass grows is read from the world itself: once, at start, the static world mesh is
// drawn from straight above into a map that keeps the topmost surface's height and colour and
// whether it is lawn. Every frame two layers of blades are drawn without any vertex data: a
// dense one near the camera and a sparse one of wider blades further out. Each blade sits in
// a cell of a grid that is fixed to the world, so blades stay put as the camera moves, and
// the near layer thins out towards its edge to the far layer's density.

import { COMMON, LIGHTING, SCENE_BINDINGS } from './shaders.js';

// Half the side of the area the map covers, in metres; the town ends at 314.
const EXTENT = 320;
const MAP_SIZE = 2048;
// Per quality: [near radius, near spacing, far radius, far spacing].
export const LAYERS = [
  [9, 0.11, 26, 0.38],
  [13, 0.095, 40, 0.3],
  [17, 0.075, 56, 0.24],
];

const MAP_WGSL = /* wgsl */ `
struct VIn {
  @location(0) pos: vec3f,
  @location(1) nrm: vec3f,
  @location(2) col: vec4f,
  @location(3) mat: vec4u,
};
struct VOut {
  @builtin(position) clip: vec4f,
  @location(0) y: f32,
  @location(1) col: vec3f,
  @location(2) lawn: f32,
};
struct FOut {
  @location(0) col: vec4f,
  @location(1) y: vec4f,
};
const EXT = ${EXTENT.toFixed(1)};
@vertex fn vs(v: VIn) -> VOut {
  var o: VOut;
  // Seen from above with north (-z) at the top; higher surfaces win the depth test.
  o.clip = vec4f(v.pos.x / EXT, -v.pos.z / EXT, clamp((v.pos.y + 20.0) / 120.0, 0.0, 1.0), 1.0);
  o.y = v.pos.y;
  o.col = v.col.rgb;
  o.lawn = select(0.0, 1.0, v.mat.w == 3u && v.nrm.y > 0.5);
  return o;
}
@fragment fn fs(i: VOut) -> FOut {
  var o: FOut;
  o.col = vec4f(i.col * i.lawn, i.lawn);
  o.y = vec4f(i.y * i.lawn, 0.0, 0.0, 1.0);
  return o;
}
`;

const GRASS_WGSL =
  COMMON +
  SCENE_BINDINGS +
  LIGHTING +
  /* wgsl */ `
@group(2) @binding(0) var map_col: texture_2d<f32>;
@group(2) @binding(1) var map_y: texture_2d<f32>;
@group(2) @binding(2) var map_smp: sampler;

override SPACING: f32 = 0.1;
override SIDE: u32 = 256u;
override R_NEAR: f32 = 12.0;
override R_FAR: f32 = 40.0;
override FAR: bool = false;
// Density of the far layer relative to the near one.
override THIN: f32 = 0.1;

const EXT = ${EXTENT.toFixed(1)};
const WIND_DIR = vec2f(0.93, 0.37);

struct BOut {
  @builtin(position) clip: vec4f,
  @location(0) wpos: vec3f,
  @location(1) nrm: vec3f,
  @location(2) col: vec3f,
  @location(3) t: f32,
};

fn hash2(p: vec2f) -> vec2f {
  return vec2f(hash21(p), hash21(p + vec2f(31.7, 11.3)));
}

fn off() -> BOut {
  var o: BOut;
  o.clip = vec4f(0.0, 0.0, -1.0, 1.0);
  return o;
}

// The wind over the field: gusts roll across it in long waves, with a slow wander.
fn wind_at(p: vec2f, t: f32) -> vec2f {
  let along = dot(p, WIND_DIR);
  let wave = 0.5 + 0.5 * sin(along * 0.21 - t * 1.6 + vnoise(p * 0.035 + vec2f(t * 0.05, 0.0)) * 5.0);
  let gust = 0.55 + 0.45 * sin(t * 0.31) * sin(t * 0.13 + 1.7);
  let side = vec2f(-WIND_DIR.y, WIND_DIR.x) * sin(along * 0.11 + t * 0.7) * 0.25;
  return (WIND_DIR + side) * (0.12 + 0.5 * wave * wave) * gust;
}

@vertex fn vs(@builtin(vertex_index) vi: u32, @builtin(instance_index) ii: u32) -> BOut {
  let cam = G.cam_pos.xz;
  let hs = f32(SIDE / 2u);
  let cell = floor(cam / SPACING) + vec2f(f32(ii % SIDE), f32(ii / SIDE)) - hs;
  let h = hash2(cell);
  let root2 = (cell + h) * SPACING;
  let r = distance(root2, cam);
  var fade = 1.0;
  if (FAR) {
    if (r < R_NEAR || r > R_FAR) { return off(); }
    fade = 1.0 - smoothstep(R_FAR * 0.7, R_FAR, r);
  } else {
    if (r > R_NEAR) { return off(); }
    // Thin out towards the edge until only as many blades are left as the far layer has.
    let keep = mix(1.0, THIN, smoothstep(R_NEAR * 0.45, R_NEAR, r));
    if (hash21(cell + vec2f(5.3, 2.9)) > keep) { return off(); }
  }

  // Lawn only, at the height of the surface below.
  var lawn = 1.0;
  var y = -0.035;
  var base = vec3f(104.0, 152.0, 78.0) / 255.0;
  if (abs(root2.x) < EXT && abs(root2.y) < EXT) {
    let uv = root2 / (2.0 * EXT) + 0.5;
    let m = textureSampleLevel(map_col, map_smp, uv, 0.0);
    lawn = m.a;
    base = m.rgb / max(m.a, 0.001);
    // Both maps are weighted by the lawn, so a wall or roof next to it does not lift a blade.
    y = textureSampleLevel(map_y, map_smp, uv, 0.0).r / max(m.a, 0.001);
  }
  if (lawn < 0.55) { return off(); }

  // Taller tufts here and there.
  let tuft = vnoise(root2 * 0.45);
  let hv = hash21(cell + vec2f(1.9, 8.1));
  var height = (0.09 + 0.15 * hv + 0.16 * tuft * tuft) * smoothstep(0.55, 0.95, lawn) * fade;
  if (FAR) { height *= 0.9; }
  if (height < 0.01) { return off(); }

  // Skip blades well outside the view.
  let root = vec3f(root2.x, y, root2.y);
  let c0 = G.view_proj * vec4f(root, 1.0);
  let c1 = G.view_proj * vec4f(root + vec3f(0.0, height, 0.0), 1.0);
  let lim = 1.15 + SPACING * 4.0;
  if ((c0.w < 0.0 && c1.w < 0.0) ||
      (c0.x > lim * c0.w && c1.x > lim * c1.w) || (c0.x < -lim * c0.w && c1.x < -lim * c1.w) ||
      (c0.y > lim * c0.w && c1.y > lim * c1.w) || (c0.y < -lim * c0.w && c1.y < -lim * c1.w)) {
    return off();
  }

  // Blade shape: two sides that taper to a tip, in three segments.
  let seg = f32(vi / 2u);
  let t = min(seg / 3.0, 1.0);
  var s = select(-1.0, 1.0, (vi & 1u) == 1u);
  if (vi >= 6u) { s = 0.0; }
  let yaw = hash21(cell + vec2f(7.7, 3.1)) * 6.2832;
  let across = vec2f(cos(yaw), sin(yaw));
  var width = select(0.011, 0.024, FAR) * (0.7 + 0.6 * hv);
  // Further away a blade stands for several.
  width *= 1.0 + r * 0.025;

  // A lean of its own plus the wind, more at the tip.
  let tm = G.cam_pos.w;
  let lean = (h - 0.5) * 0.7;
  let flutter = vec2f(sin(tm * 4.3 + hv * 40.0), cos(tm * 3.7 + hv * 23.0)) * 0.05;
  var bend = lean + (wind_at(root2, tm) + flutter) * (0.7 + 0.6 * hv);
  let bl = length(bend);
  if (bl > 0.95) { bend *= 0.95 / bl; }
  let k = t * t;
  let rise = height * t * sqrt(max(0.15, 1.0 - k * dot(bend, bend)));
  let side = across * (width * (1.0 - t * 0.85) * s);
  let p = root + vec3f(bend.x * height * k + side.x, rise, bend.y * height * k + side.y);

  // Facing: across the blade, bent back by the curve; lit more like the lawn than a card.
  let tang = normalize(vec3f(bend.x * 2.0 * t, 1.0, bend.y * 2.0 * t));
  var n = normalize(cross(vec3f(across.x, 0.0, across.y), tang));
  let to_cam = G.cam_pos.xyz - p;
  if (dot(n, to_cam) < 0.0) { n = -n; }
  n = normalize(mix(n, vec3f(0.0, 1.0, 0.0), 0.55));

  // The lawn's own colour, varied per blade and fading to straw at the tips.
  let pf = fbm(root2 * 0.11);
  var col = base * (0.72 + pf * 0.55);
  let stripe = sin(root2.x * 0.55 + sin(root2.y * 0.05) * 2.0) * 0.5 + 0.5;
  col = mix(col, col * vec3f(1.12, 1.06, 0.8), stripe * 0.22);
  // Patches of deeper green and of drier, yellower grass, and blade to blade variety.
  let blot = vnoise(root2 * 0.17 + vec2f(3.1, 7.7));
  col *= mix(vec3f(0.78, 0.86, 0.74), vec3f(1.08, 1.02, 0.78), blot);
  let pick = hash21(cell + vec2f(4.4, 6.6));
  col *= 0.68 + 0.45 * pick;
  if (pick > 0.93) { col = mix(col, vec3f(0.55, 0.52, 0.36), 0.55); }
  col = mix(col, col * vec3f(1.12, 1.08, 0.8), t * t * 0.4 * hv);
  col *= 0.86;

  var o: BOut;
  o.clip = G.view_proj * vec4f(p, 1.0);
  o.wpos = p;
  o.nrm = n;
  o.col = col;
  o.t = t;
  return o;
}

@fragment fn fs(i: BOut) -> @location(0) vec4f {
  let night = G.sun_dir.w;
  let n = normalize(i.nrm);
  let to_cam = G.cam_pos.xyz - i.wpos;
  let dist = length(to_cam);
  let v = to_cam / max(dist, 1e-4);
  // Darker down among the blades.
  let ao = mix(0.22, 1.0, smoothstep(0.0, 0.9, i.t));
  let albedo = to_lin(i.col) * ao;
  let L = G.sun_dir.xyz;
  let ndl = max(dot(n, L) * 0.7 + 0.3, 0.0);
  let sh = shadow_at(i.wpos + vec3f(0.0, 0.03, 0.0), 0.7);
  let sun = G.sun_col.rgb * G.sun_col.w;
  // Light through the blade when looking towards the sun.
  let thru = pow(max(dot(-v, L), 0.0), 3.0) * 0.45 * i.t;
  let sky_amb = mix(G.sky_horizon.rgb, G.sky_zenith.rgb, 0.55) * 1.05 + sun * 0.035;
  let amb = mix(G.ground_amb.rgb * 0.45, sky_amb, n.y * 0.5 + 0.5);
  var c = albedo * (sun * (ndl + thru) * sh + amb);
  // A soft sheen on the upper blades.
  let hh = normalize(L + v);
  c += sun * sh * 0.03 * pow(max(dot(n, hh), 0.0), 24.0) * i.t;

  if (G.hl_pos0.w > 0.5) {
    var hl = 0.0;
    for (var k = 0; k < 2; k++) {
      var lp = G.hl_pos0.xyz;
      if (k == 1) { lp = G.hl_pos1.xyz; }
      let d = i.wpos - lp;
      let dl = length(d);
      let dn = d / max(dl, 1e-3);
      let cone = smoothstep(G.hl_dir.w, G.hl_dir.w + 0.09, dot(dn, G.hl_dir.xyz));
      let att = 1.0 / (1.0 + dl * dl * 0.012) * (1.0 - smoothstep(G.hl_pos1.w * 0.6, G.hl_pos1.w, dl));
      hl += cone * att * (0.4 + 0.6 * max(dot(n, -dn), 0.0));
    }
    c += albedo * vec3f(1.0, 0.95, 0.84) * hl * 11.0;
  }

  let fog = 1.0 - exp(-dist * G.sky_horizon.w);
  c = mix(c, G.fog_col.rgb * SKY_GAIN * (0.85 + 0.15 * (1.0 - night)), fog);
  c = aces(c * G.sky_zenith.w);
  return vec4f(encode(c), 1.0);
}
`;

export class Grass {
  /**
   * @param {GPUDevice} device
   * @param {{ format: GPUTextureFormat, samples: number, quality: number, l0: GPUBindGroupLayout, l1: GPUBindGroupLayout }} o
   */
  constructor(device, o) {
    this.device = device;
    this.ready = false;
    const [rn, sn, rf, sf] = LAYERS[o.quality] ?? LAYERS[1];
    const side = (r, s) => Math.ceil((2 * r) / s / 2) * 2 + 2;
    this.layers = [
      { side: side(rn, sn), consts: { SPACING: sn, R_NEAR: rn, R_FAR: rf, FAR: 0, THIN: (sn / sf) ** 2 } },
      { side: side(rf, sf), consts: { SPACING: sf, R_NEAR: rn, R_FAR: rf, FAR: 1, THIN: 1 } },
    ];
    for (const l of this.layers) l.consts.SIDE = l.side;
    this.l2 = device.createBindGroupLayout({
      entries: [
        { binding: 0, visibility: GPUShaderStage.VERTEX, texture: { sampleType: 'float' } },
        { binding: 1, visibility: GPUShaderStage.VERTEX, texture: { sampleType: 'float' } },
        { binding: 2, visibility: GPUShaderStage.VERTEX, sampler: { type: 'filtering' } },
      ],
    });
    this.o = o;
  }

  /**
   * Draws the map of the lawn from the static world mesh, then builds the blade pipelines.
   * @param {GPUBuffer} vbuf
   * @param {GPUBuffer} ibuf
   * @param {number[]} world first index, index count and base vertex of the world mesh
   * @param {GPUVertexBufferLayout} layout
   */
  async init(vbuf, ibuf, world, layout) {
    const { device, o } = this;
    const usage = GPUTextureUsage.RENDER_ATTACHMENT | GPUTextureUsage.TEXTURE_BINDING;
    this.mapCol = device.createTexture({ size: [MAP_SIZE, MAP_SIZE], format: 'rgba8unorm', usage });
    this.mapY = device.createTexture({ size: [MAP_SIZE, MAP_SIZE], format: 'r16float', usage });
    const depth = device.createTexture({ size: [MAP_SIZE, MAP_SIZE], format: 'depth32float', usage: GPUTextureUsage.RENDER_ATTACHMENT });
    const mod = device.createShaderModule({ code: MAP_WGSL });
    const mapPipe = device.createRenderPipeline({
      layout: 'auto',
      vertex: { module: mod, entryPoint: 'vs', buffers: [layout] },
      fragment: { module: mod, entryPoint: 'fs', targets: [{ format: 'rgba8unorm' }, { format: 'r16float' }] },
      primitive: { topology: 'triangle-list', cullMode: 'none' },
      depthStencil: { format: 'depth32float', depthWriteEnabled: true, depthCompare: 'greater' },
    });
    const enc = device.createCommandEncoder();
    const pass = enc.beginRenderPass({
      colorAttachments: [
        { view: this.mapCol.createView(), loadOp: 'clear', storeOp: 'store', clearValue: { r: 0, g: 0, b: 0, a: 0 } },
        { view: this.mapY.createView(), loadOp: 'clear', storeOp: 'store', clearValue: { r: 0, g: 0, b: 0, a: 1 } },
      ],
      depthStencilAttachment: { view: depth.createView(), depthClearValue: 0, depthLoadOp: 'clear', depthStoreOp: 'discard' },
    });
    pass.setPipeline(mapPipe);
    pass.setVertexBuffer(0, vbuf);
    pass.setIndexBuffer(ibuf, 'uint32');
    pass.drawIndexed(world[1], 1, world[0], world[2], 0);
    pass.end();
    device.queue.submit([enc.finish()]);
    depth.destroy();

    const smp = device.createSampler({ magFilter: 'linear', minFilter: 'linear', addressModeU: 'clamp-to-edge', addressModeV: 'clamp-to-edge' });
    this.bg = device.createBindGroup({
      layout: this.l2,
      entries: [
        { binding: 0, resource: this.mapCol.createView() },
        { binding: 1, resource: this.mapY.createView() },
        { binding: 2, resource: smp },
      ],
    });
    const module = device.createShaderModule({ code: GRASS_WGSL });
    const pl = device.createPipelineLayout({ bindGroupLayouts: [o.l0, o.l1, this.l2] });
    const pipes = await Promise.all(
      this.layers.map((l) =>
        device.createRenderPipelineAsync({
          layout: pl,
          vertex: { module, entryPoint: 'vs', constants: l.consts },
          fragment: { module, entryPoint: 'fs', targets: [{ format: o.format }] },
          primitive: { topology: 'triangle-strip', cullMode: 'none' },
          depthStencil: { format: 'depth32float', depthWriteEnabled: true, depthCompare: 'greater' },
          multisample: { count: o.samples },
        }),
      ),
    );
    this.layers.forEach((l, i) => (l.pipe = pipes[i]));
    this.ready = true;
  }

  /** Draws both layers; the scene bind groups 0 and 1 are already set. */
  draw(pass) {
    if (!this.ready) return;
    pass.setBindGroup(2, this.bg);
    for (const l of this.layers) {
      pass.setPipeline(l.pipe);
      pass.draw(7, l.side * l.side);
    }
  }

  destroy() {
    this.ready = false;
    this.mapCol?.destroy();
    this.mapY?.destroy();
  }
}
