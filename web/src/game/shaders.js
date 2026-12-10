// WGSL shaders for the hand-written WebGPU renderer.

export const COMMON = /* wgsl */ `
struct Globals {
  view_proj: mat4x4f,
  inv_view_proj: mat4x4f,
  shadow_vp: mat4x4f,
  cam_pos: vec4f,      // xyz, time
  sun_dir: vec4f,      // xyz, night amount
  sun_col: vec4f,      // rgb, intensity
  sky_zenith: vec4f,   // rgb, exposure
  sky_horizon: vec4f,  // rgb, fog density
  ground_amb: vec4f,   // rgb, mirror pass flag
  hl_pos0: vec4f,      // xyz, headlights on
  hl_pos1: vec4f,      // xyz, range
  hl_dir: vec4f,       // xyz, cos(cutoff)
  misc: vec4f,
  fog_col: vec4f,
};
struct Inst {
  model: mat4x4f,
  tint: vec4f,
  lamp_a: vec4f,
  lamp_b: vec4f,
};
@group(0) @binding(0) var<uniform> G: Globals;
@group(1) @binding(0) var<storage, read> insts: array<Inst>;

struct VIn {
  @location(0) pos: vec3f,
  @location(1) nrm: vec3f,
  @location(2) col: vec4f,
  @location(3) mat: vec4u,
  @builtin(instance_index) inst: u32,
};
`;

export const SHADOW_WGSL = COMMON + /* wgsl */ `
@vertex fn vs(v: VIn) -> @builtin(position) vec4f {
  let w = insts[v.inst].model * vec4f(v.pos, 1.0);
  return G.view_proj * w;
}
`;

export const SCENE_BINDINGS = /* wgsl */ `
@group(0) @binding(1) var shadow_tex: texture_depth_2d;
@group(0) @binding(2) var shadow_smp: sampler_comparison;
@group(0) @binding(3) var atlas_tex: texture_2d<f32>;
@group(0) @binding(4) var lin_smp: sampler;
@group(0) @binding(5) var mirror_tex: texture_2d<f32>;

fn hash21(p: vec2f) -> f32 {
  var q = fract(p * vec2f(123.34, 456.21));
  q += dot(q, q + 45.32);
  return fract(q.x * q.y);
}
fn vnoise(p: vec2f) -> f32 {
  let i = floor(p);
  let f = fract(p);
  let u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash21(i), hash21(i + vec2f(1.0, 0.0)), u.x),
             mix(hash21(i + vec2f(0.0, 1.0)), hash21(i + vec2f(1.0, 1.0)), u.x), u.y);
}
fn fbm(p: vec2f) -> f32 {
  var a = 0.5;
  var s = 0.0;
  var q = p;
  for (var i = 0; i < 4; i++) {
    s += a * vnoise(q);
    q = q * 2.03 + vec2f(17.1, 9.2);
    a *= 0.5;
  }
  return s;
}
fn to_lin(c: vec3f) -> vec3f {
  return c * (c * (c * 0.305306011 + 0.682171111) + 0.012522878);
}
fn aces(x: vec3f) -> vec3f {
  let a = x * (2.51 * x + 0.03);
  let b = x * (2.43 * x + 0.59) + 0.14;
  return clamp(a / b, vec3f(0.0), vec3f(1.0));
}
// The main view writes sRGB-encoded colour into a plain 8-bit canvas. Mirror views render
// into an sRGB texture, which encodes on its own.
fn encode(c: vec3f) -> vec3f {
  if (G.ground_amb.w > 0.5) { return c; }
  let x = clamp(c, vec3f(0.0), vec3f(1.0));
  let lo = x * 12.92;
  let hi = 1.055 * pow(x, vec3f(1.0 / 2.4)) - 0.055;
  return select(hi, lo, x <= vec3f(0.0031308));
}

// The sky is much brighter than the ground it lights.
const SKY_GAIN = 2.3;

// Sky radiance for a view direction.
fn sky(dir: vec3f, with_sun: bool) -> vec3f {
  let night = G.sun_dir.w;
  let up = max(dir.y, 0.0);
  var c = mix(G.sky_horizon.rgb, G.sky_zenith.rgb, pow(up, 0.42));
  // Below the horizon: fade into the fog colour.
  c = mix(c, G.fog_col.rgb * 0.85, smoothstep(0.0, -0.12, dir.y));
  let sd = max(dot(dir, G.sun_dir.xyz), 0.0);
  let suncol = G.sun_col.rgb * G.sun_col.w;
  c += suncol * 0.045 * pow(sd, 6.0) + suncol * 0.12 * pow(sd, 48.0);
  if (dir.y > 0.015) {
    // A thin layer of drifting clouds.
    let uv = dir.xz / (dir.y + 0.08) * 0.75 + vec2f(G.cam_pos.w * 0.004, G.cam_pos.w * 0.0015);
    let d = fbm(uv * 1.3);
    let cover = smoothstep(0.52, 0.82, d) * smoothstep(0.015, 0.16, dir.y);
    let lit = mix(G.sky_horizon.rgb * 0.9, vec3f(1.0), 0.55) * (0.35 + 0.65 * (1.0 - night)) + suncol * 0.08;
    c = mix(c, lit * (1.0 - night * 0.86), cover * 0.82);
    // Stars.
    if (night > 0.5) {
      let g = floor(dir.xz / (dir.y + 0.3) * 220.0);
      let h = hash21(g);
      c += vec3f(0.9, 0.95, 1.0) * step(0.9965, h) * (night - 0.5) * 1.6 * (1.0 - cover) * up;
    }
  }
  c *= SKY_GAIN;
  if (with_sun) {
    c += suncol * 30.0 * smoothstep(0.99955, 0.9998, sd);
  }
  return c;
}
`;

// Shadow lookup and lamp channels, shared by the scene and the vehicle models.
export const LIGHTING = /* wgsl */ `
fn shadow_at(wpos: vec3f, ndl: f32) -> f32 {
  let p = G.shadow_vp * vec4f(wpos, 1.0);
  let uv = vec2f(p.x * 0.5 + 0.5, 0.5 - p.y * 0.5);
  if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0 || p.z > 1.0) {
    return 1.0;
  }
  let bias = 0.0009 + 0.0022 * (1.0 - ndl);
  let texel = 1.0 / 2048.0;
  var s = 0.0;
  for (var y = -1; y <= 1; y++) {
    for (var x = -1; x <= 1; x++) {
      s += textureSampleCompareLevel(shadow_tex, shadow_smp, uv + vec2f(f32(x), f32(y)) * texel * 1.2, p.z - bias);
    }
  }
  // Fade out at the edge of the shadowed area.
  let e = max(abs(uv.x - 0.5), abs(uv.y - 0.5)) * 2.0;
  return mix(s / 9.0, 1.0, smoothstep(0.86, 1.0, e));
}

fn lamp_value(i: u32, ch: u32) -> f32 {
  if (ch < 4u) { return insts[i].lamp_a[ch]; }
  return insts[i].lamp_b[ch - 4u];
}
`;

export const SKY_WGSL = COMMON + SCENE_BINDINGS + /* wgsl */ `
struct SOut { @builtin(position) clip: vec4f, @location(0) ndc: vec2f };
@vertex fn vs(@builtin(vertex_index) i: u32) -> SOut {
  let p = vec2f(f32((i << 1u) & 2u), f32(i & 2u)) * 2.0 - 1.0;
  var o: SOut;
  o.clip = vec4f(p, 0.0, 1.0);
  o.ndc = p;
  return o;
}
@fragment fn fs(i: SOut) -> @location(0) vec4f {
  let a = G.inv_view_proj * vec4f(i.ndc, 1.0, 1.0);
  let b = G.inv_view_proj * vec4f(i.ndc, 0.5, 1.0);
  let dir = normalize(b.xyz / b.w - a.xyz / a.w);
  let c = sky(dir, true) * G.sky_zenith.w;
  // A little dither hides banding in the smooth gradient.
  let d = (hash21(i.clip.xy) - 0.5) / 255.0;
  return vec4f(encode(aces(c)) + d, 1.0);
}
`;

export const SCENE_WGSL = COMMON + SCENE_BINDINGS + LIGHTING + /* wgsl */ `
struct VOut {
  @builtin(position) clip: vec4f,
  @location(0) wpos: vec3f,
  @location(1) nrm: vec3f,
  @location(2) col: vec4f,
  @location(3) @interpolate(flat) mat: vec4u,
  @location(4) @interpolate(flat) inst: u32,
  @location(5) lpos: vec3f,
};

@vertex fn vs(v: VIn) -> VOut {
  let m = insts[v.inst].model;
  let w = m * vec4f(v.pos, 1.0);
  var o: VOut;
  o.clip = G.view_proj * w;
  o.wpos = w.xyz;
  o.nrm = (m * vec4f(v.nrm, 0.0)).xyz;
  o.col = v.col;
  o.mat = v.mat;
  o.inst = v.inst;
  o.lpos = v.pos;
  return o;
}

// Radius of the blades of grass around the camera (0: none).
override GRASS_R: f32 = 0.0;

const K_PAINT = 1u; const K_ASPHALT = 2u; const K_GRASS = 3u; const K_ATLAS = 4u;
const K_MIRROR = 5u; const K_GLASS = 6u; const K_FOLIAGE = 7u; const K_LAMP0 = 8u;
const K_CONCRETE = 16u; const K_GUIDE = 17u; const K_PAINTLINE = 18u; const K_TYRE = 19u;
const K_WINDOWS = 20u; const K_NIGHTLAMP = 21u;

@fragment fn fs(i: VOut, @builtin(front_facing) front: bool) -> @location(0) vec4f {
  let kind = i.mat.w;
  var rough = f32(i.mat.x) / 255.0;
  var metal = f32(i.mat.y) / 255.0;
  let emis = f32(i.mat.z) / 255.0;
  let tint = insts[i.inst].tint;
  let night = G.sun_dir.w;
  let uv = i.col.xy * (255.0 / 240.0);
  let duvx = dpdx(uv);
  let duvy = dpdy(uv);

  if (kind == K_GUIDE) {
    let c = to_lin(i.col.rgb) * tint.rgb * 1.5;
    return vec4f(encode(c), i.col.a * tint.a);
  }
  if (kind == K_MIRROR) {
    // Mirror atlas: centre strip on top, left and right mirrors below.
    let idx = u32(i.col.b * 255.0 + 0.5);
    var u = uv.x;
    if (idx < 3u) { u = 1.0 - u; }
    var rect = vec4f(0.0, 0.0, 1.0, 0.5);
    if (idx == 1u) { rect = vec4f(0.0, 0.5, 0.5, 0.5); }
    if (idx == 2u) { rect = vec4f(0.5, 0.5, 0.5, 0.5); }
    let m = textureSampleLevel(mirror_tex, lin_smp, rect.xy + vec2f(u, uv.y) * rect.zw, 0.0).rgb;
    if (G.ground_amb.w > 0.5) { return vec4f(0.03, 0.035, 0.04, 1.0); }
    return vec4f(encode(m * 0.9 + vec3f(0.004)), 1.0);
  }

  var n = normalize(i.nrm);
  if (!front) { n = -n; }
  let to_cam = G.cam_pos.xyz - i.wpos;
  let dist = length(to_cam);
  let v = to_cam / max(dist, 1e-4);
  var albedo = to_lin(i.col.rgb);
  var emissive = vec3f(0.0);
  var alpha = 1.0;
  let detail = 1.0 - smoothstep(18.0, 60.0, dist);
  // Inner side of a body shell: lit by light bouncing around the cabin.
  var inside = false;

  if (kind == K_PAINT) {
    albedo *= tint.rgb;
    if (!front) { albedo = vec3f(0.3, 0.305, 0.315); rough = 0.95; metal = 0.0; inside = true; }
  } else if (kind == K_ASPHALT) {
    let g = vnoise(i.wpos.xz * 22.0) - 0.5;
    let p = fbm(i.wpos.xz * 0.23) - 0.5;
    albedo *= 1.0 + g * 0.22 * detail + p * 0.3;
    rough = clamp(rough + g * 0.1, 0.5, 1.0);
  } else if (kind == K_GRASS) {
    let p = fbm(i.wpos.xz * 0.11);
    let g = vnoise(i.wpos.xz * 14.0) - 0.5;
    let stripe = sin(i.wpos.x * 0.55 + sin(i.wpos.z * 0.05) * 2.0) * 0.5 + 0.5;
    albedo *= 0.72 + p * 0.55 + g * 0.3 * detail;
    albedo = mix(albedo, albedo * vec3f(1.12, 1.06, 0.8), stripe * 0.22);
    // Under the blades of grass near the camera the soil lies in their shade.
    if (GRASS_R > 0.0) { albedo *= 1.0 - 0.4 * clamp((GRASS_R - dist) / (GRASS_R * 0.4 + 0.01), 0.0, 1.0); }
  } else if (kind == K_ATLAS) {
    let t = textureSampleGrad(atlas_tex, lin_smp, uv, duvx, duvy);
    if (t.a < 0.5) { discard; }
    albedo = t.rgb;
    emissive = t.rgb * emis * (0.25 + 0.75 * night);
  } else if (kind == K_FOLIAGE) {
    let g = vnoise(i.wpos.xz * 3.1 + i.wpos.yy * 2.3);
    albedo *= 0.62 + g * 0.75;
  } else if (kind >= K_LAMP0 && kind < K_LAMP0 + 8u) {
    let on = lamp_value(i.inst, kind - K_LAMP0);
    emissive = albedo * (0.02 + on * (0.6 + 8.4 * emis));
    albedo *= 0.25 + 0.5 * on;
  } else if (kind == K_CONCRETE) {
    let p = fbm(i.wpos.xz * 0.9 + i.wpos.yy * 0.7) - 0.5;
    albedo *= 1.0 + p * 0.22;
  } else if (kind == K_PAINTLINE) {
    let w = fbm(i.wpos.xz * 2.4);
    albedo *= 0.78 + 0.3 * smoothstep(0.25, 0.6, w);
  } else if (kind == K_WINDOWS) {
    // Building windows: some rooms are lit after dark.
    let cell = floor(vec2f(i.wpos.x * 0.42 + i.wpos.z * 0.42, i.wpos.y * 0.36));
    let lit = step(0.55, hash21(cell)) * night;
    emissive = vec3f(1.0, 0.82, 0.52) * lit * 1.4;
    rough = 0.12;
  } else if (kind == K_NIGHTLAMP) {
    emissive = albedo * (0.05 + night * 7.0);
  }

  let L = G.sun_dir.xyz;
  var ndl = dot(n, L);
  if (kind == K_FOLIAGE) { ndl = ndl * 0.6 + 0.4; }
  ndl = max(ndl, 0.0);
  let ndv = max(dot(n, v), 0.001);
  let h = normalize(L + v);
  let ndh = max(dot(n, h), 0.0);
  let sh = shadow_at(i.wpos + n * 0.03, ndl);
  let sun = G.sun_col.rgb * G.sun_col.w;

  // Specular (GGX) and Fresnel.
  let a = max(rough * rough, 0.02);
  let a2 = a * a;
  let dd = ndh * ndh * (a2 - 1.0) + 1.0;
  let D = a2 / (3.14159 * dd * dd);
  let f0 = mix(vec3f(0.04), albedo, metal);
  let fres = f0 + (1.0 - f0) * pow(1.0 - max(dot(h, v), 0.0), 5.0);
  let spec = D * fres / (4.0 * max(ndl * ndv, 0.08) + 0.2);

  // Hemispherical ambient with a touch of bounce.
  let sky_amb = mix(G.sky_horizon.rgb, G.sky_zenith.rgb, 0.55) * 1.05 + sun * 0.035;
  var amb = mix(G.ground_amb.rgb * (0.35 + 0.3 * G.sun_col.w * 0.3), sky_amb, n.y * 0.5 + 0.5);
  if (inside) {
    let a0 = sky_amb * 0.8 + G.ground_amb.rgb * 0.3;
    amb = mix(a0, vec3f(dot(a0, vec3f(0.3, 0.5, 0.2))), 0.7);
  }
  let diff = albedo * (1.0 - metal);
  var c = diff * (sun * ndl * sh + amb) + spec * sun * ndl * sh;

  // Reflection of the sky on smooth surfaces.
  let r = reflect(-v, n);
  let fenv = f0 + (max(vec3f(1.0 - rough), f0) - f0) * pow(1.0 - ndv, 5.0);
  let gloss = (1.0 - rough) * (1.0 - rough);
  c += sky(r, false) * fenv * gloss * mix(0.55, 1.0, sh);

  // Headlights of the player's vehicle.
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
      hl += cone * att * max(dot(n, -dn), 0.0);
    }
    c += diff * vec3f(1.0, 0.95, 0.84) * hl * 11.0;
  }
  c += emissive;

  if (kind == K_GLASS) {
    let f = 0.04 + 0.96 * pow(1.0 - ndv, 5.0);
    let refl = sky(r, false) * f * 1.2 + spec * sun * ndl * sh;
    let body = to_lin(i.col.rgb) * 0.05 * (sun * 0.2 + amb);
    c = refl + body;
    alpha = clamp(0.42 + f * 0.55, 0.0, 0.96);
    if (!front) { alpha *= 0.22; c *= 0.5; }
  }

  // Fog and tone mapping.
  let fog = 1.0 - exp(-dist * G.sky_horizon.w);
  c = mix(c, G.fog_col.rgb * SKY_GAIN * (0.85 + 0.15 * (1.0 - night)), fog);
  c = aces(c * G.sky_zenith.w);
  return vec4f(encode(c), alpha);
}
`;
