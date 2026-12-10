// WGSL for the detailed vehicle models: textured PBR with clear-coat paint, glass, lamp lenses,
// working mirrors and rotor blades. Shares the scene's globals, sky and shadow lookup.

import { COMMON, LIGHTING, SCENE_BINDINGS } from './shaders.js';

const MODEL_IO = /* wgsl */ `
struct MIn {
  @location(0) pos: vec3f,
  @location(1) nrm: vec4f,
  @location(2) uv: vec2f,
  @location(3) col: vec4f,
  @location(4) mat: vec4u,    // roughness, metallic, lamp code or mirror view, kind
  @builtin(instance_index) inst: u32,
};

const M_PAINT = 1u; const M_GLASS = 2u; const M_LENS = 3u; const M_MIRROR = 4u;
const M_ROTOR = 5u; const M_DISC = 6u; const M_COAT = 7u; const M_LEAF = 8u;

// Trees (tint alpha 4) move in the wind: the whole crown leans and sways with height, and
// the leaves flutter on top of that. lamp_a.y holds a phase of its own for each tree.
fn wind(p: vec3f, kind: u32, inst: Inst, t: f32) -> vec3f {
  if (inst.tint.a < 3.5) { return p; }
  let ph = inst.lamp_a.y;
  let h = max(p.y, 0.0);
  let bend = h * h * 0.0016;
  let gust = 0.6 + 0.4 * sin(t * 0.37 + ph * 0.5);
  var d = vec3f(sin(t * 1.1 + ph) + 0.35 * sin(t * 2.3 + ph * 1.7), 0.0, 0.6 * sin(t * 0.9 + ph * 1.3)) * bend * gust;
  if (kind == M_LEAF) {
    let q = dot(p, vec3f(1.7, 2.3, 1.3));
    d += vec3f(sin(t * 6.1 + q), sin(t * 7.3 + q * 1.3) * 0.6, cos(t * 5.3 + q * 0.7)) * 0.022 * gust * smoothstep(0.5, 3.0, h);
  }
  return p + d;
}

// Alpha-tested surfaces: with multisampling the edge becomes coverage (alpha to coverage),
// without it a plain cut at one half.
override A2C: bool = false;

// Rotor blades are modelled straight: they hang from the hub at rest and cone up at speed.
fn rotor_bend(p: vec3f, kind: u32, tip: f32) -> vec3f {
  if (kind != M_ROTOR && kind != M_DISC) { return p; }
  let t = clamp((length(p.xz) - 0.6) / 8.55, 0.0, 1.1);
  return vec3f(p.x, p.y + tip * t * t, p.z);
}
`;

export const MODEL_SHADOW_WGSL = COMMON + MODEL_IO + /* wgsl */ `
@vertex fn vs(v: MIn) -> @builtin(position) vec4f {
  let la = insts[v.inst].lamp_a;
  let kind = v.mat.w;
  // Blades that have blurred into a disc throw no shadow; the hub still does.
  if (kind == M_ROTOR && la.y > 0.4 && length(v.pos.xz) > 1.1) { return vec4f(0.0, 0.0, 2.0, 1.0); }
  let w = insts[v.inst].model * vec4f(wind(rotor_bend(v.pos, kind, la.x), kind, insts[v.inst], G.cam_pos.w), 1.0);
  return G.view_proj * w;
}

// Leaves and blossom cast shadows through their cut-outs.
@group(2) @binding(2) var cut_tex: texture_2d<f32>;
@group(2) @binding(3) var cut_smp: sampler;
struct SOut { @builtin(position) clip: vec4f, @location(0) uv: vec2f };
@vertex fn vs_cut(v: MIn) -> SOut {
  let w = insts[v.inst].model * vec4f(wind(v.pos, v.mat.w, insts[v.inst], G.cam_pos.w), 1.0);
  return SOut(G.view_proj * w, v.uv);
}
@fragment fn fs_cut(i: SOut) {
  if (textureSample(cut_tex, cut_smp, i.uv).b < 0.5) { discard; }
}
`;

export const MODEL_WGSL = COMMON + SCENE_BINDINGS + LIGHTING + MODEL_IO + /* wgsl */ `
@group(2) @binding(0) var tex_a: texture_2d<f32>;   // base colour
@group(2) @binding(1) var tex_b: texture_2d<f32>;   // normal x, normal y, roughness
@group(2) @binding(2) var tex_c: texture_2d<f32>;   // occlusion, metallic, emission
@group(2) @binding(3) var rep_smp: sampler;

struct MOut {
  @builtin(position) clip: vec4f,
  @location(0) wpos: vec3f,
  @location(1) nrm: vec3f,
  @location(2) uv: vec2f,
  @location(3) col: vec4f,
  @location(4) @interpolate(flat) mat: vec4u,
  @location(5) @interpolate(flat) inst: u32,
  @location(6) lpos: vec3f,
};

@vertex fn vs(v: MIn) -> MOut {
  let m = insts[v.inst].model;
  let p = wind(rotor_bend(v.pos, v.mat.w, insts[v.inst].lamp_a.x), v.mat.w, insts[v.inst], G.cam_pos.w);
  let w = m * vec4f(p, 1.0);
  var o: MOut;
  o.clip = G.view_proj * w;
  o.wpos = w.xyz;
  o.nrm = (m * vec4f(v.nrm.xyz, 0.0)).xyz;
  o.uv = v.uv;
  o.col = v.col;
  o.mat = v.mat;
  o.inst = v.inst;
  o.lpos = v.pos;
  return o;
}

fn shadow_tap(wpos: vec3f) -> f32 {
  let p = G.shadow_vp * vec4f(wpos, 1.0);
  let uv = vec2f(p.x * 0.5 + 0.5, 0.5 - p.y * 0.5);
  if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0 || p.z > 1.0) { return 1.0; }
  return textureSampleCompareLevel(shadow_tex, shadow_smp, uv, p.z - 0.0016);
}

// What a polished surface shows in direction r: the sky, a dark skyline of trees and buildings,
// and below it the road, with the vehicle's own shadow on it.
fn env(r: vec3f, wpos: vec3f, height: f32) -> vec3f {
  let sun = G.sun_col.rgb * G.sun_col.w;
  let sky_amb = mix(G.sky_horizon.rgb, G.sky_zenith.rgb, 0.55) * 1.05;
  let up = normalize(vec3f(r.x, max(r.y, 0.0) + 1e-4, r.z));
  var c = sky(up, false);
  let skyline = G.ground_amb.rgb * (sun * 0.12 + sky_amb * 0.5);
  c = mix(c, skyline, (1.0 - smoothstep(0.015, 0.085, r.y)) * 0.82);
  var lit = 1.0;
  if (r.y < -0.002 && height > 0.0) {
    let t = min(height / -r.y, 40.0);
    let gp = wpos + r * t;
    lit = shadow_tap(vec3f(gp.x, wpos.y - height + 0.04, gp.z));
  }
  let road = vec3f(0.078, 0.08, 0.085) * (sun * max(G.sun_dir.y, 0.0) * lit + sky_amb);
  return mix(c, road, smoothstep(0.0, -0.05, r.y));
}

fn lamp_col(code: u32) -> vec3f {
  switch code {
    case 1u, 6u: { return vec3f(1.0, 0.045, 0.03); }
    case 2u, 3u: { return vec3f(1.0, 0.42, 0.02); }
    case 4u: { return vec3f(1.0, 0.95, 0.84); }
    case 5u: { return vec3f(1.0, 1.0, 1.0); }
    default: { return vec3f(0.75, 0.88, 1.0); }
  }
}

fn lamp_on(inst: u32, code: u32, lpos: vec3f) -> f32 {
  if (code == 0u || code > 7u) { return 0.0; }
  var on = lamp_value(inst, code - 1u);
  if (code == 6u) {
    // Emergency lights flash in bursts, the two sides taking turns.
    let f = fract(G.cam_pos.w * 1.6 + select(0.0, 0.5, lpos.x > 0.0));
    on *= step(f, 0.5) * step(fract(f * 6.0), 0.58);
  }
  return on;
}

/** Cut-out alpha that keeps its coverage in the smaller mip levels instead of thinning out. */
fn cut_alpha(a: f32, uv: vec2f) -> f32 {
  let size = vec2f(textureDimensions(tex_c, 0));
  let d = max(dot(dpdx(uv * size), dpdx(uv * size)), dot(dpdy(uv * size), dpdy(uv * size)));
  let mip = max(0.5 * log2(max(d, 1e-8)), 0.0);
  return a * (1.0 + mip * 0.25);
}

@fragment fn fs(i: MOut, @builtin(front_facing) front: bool) -> @location(0) vec4f {
  let ta = textureSample(tex_a, rep_smp, i.uv);
  let tb = textureSample(tex_b, rep_smp, i.uv);
  let tc = textureSample(tex_c, rep_smp, i.uv);
  let dp1 = dpdx(i.wpos);
  let dp2 = dpdy(i.wpos);
  let du1 = dpdx(i.uv);
  let du2 = dpdy(i.uv);
  // Derivatives first, while every pixel of the quad is still running.
  let ca = cut_alpha(tc.b, i.uv);
  let cw = fwidth(ca);

  let kind = i.mat.w;
  let code = i.mat.z;
  let tint = insts[i.inst].tint;
  let la = insts[i.inst].lamp_a;
  let lb = insts[i.inst].lamp_b;
  let night = G.sun_dir.w;
  let mirror_pass = G.ground_amb.w > 0.5;
  // The vehicle the player sits in, seen from the driver's seat.
  let own = tint.a > 1.5 && tint.a < 3.5;

  var cut = 1.0;
  if (kind == M_LEAF) {
    cut = ca;
    if (A2C) {
      // Sharpen to about a pixel so alpha to coverage gives a crisp, anti-aliased edge.
      cut = clamp((cut - 0.5) / max(cw, 1e-4) + 0.5, 0.0, 1.0);
      if (cut <= 0.0) { discard; }
    } else if (cut < 0.5) {
      discard;
    }
  }

  if (kind == M_ROTOR) {
    // The hub stays solid; the blades thin out as they speed up.
    let fade = la.y * step(1.1, length(i.lpos.xz));
    let dither = fract(52.9829189 * fract(dot(floor(i.clip.xy), vec2f(0.06711056, 0.00583715))));
    if (fade > 0.0 && fade >= dither) { discard; }
  }
  if (kind == M_MIRROR && own && !mirror_pass) {
    // Mirror atlas: centre strip on top, left and right mirrors below.
    var rect = vec4f(0.0, 0.0, 1.0, 0.5);
    if (code == 1u) { rect = vec4f(0.0, 0.5, 0.5, 0.5); }
    if (code == 2u) { rect = vec4f(0.5, 0.5, 0.5, 0.5); }
    let muv = clamp(vec2f(1.0 - i.uv.x, i.uv.y), vec2f(0.004), vec2f(0.996));
    let m = textureSampleLevel(mirror_tex, lin_smp, rect.xy + muv * rect.zw, 0.0).rgb;
    return vec4f(encode(m * 0.9 + vec3f(0.004)), 1.0);
  }

  var ng = normalize(i.nrm);
  // Leaf cards carry the crown's outward normal on both sides; everything else turns round.
  if (!front && kind != M_LEAF) { ng = -ng; }
  let to_cam = G.cam_pos.xyz - i.wpos;
  let dist = length(to_cam);
  let v = to_cam / max(dist, 1e-4);

  // Normal map without stored tangents: the frame comes from how position and UV change
  // across the pixel. glTF maps have green pointing up the image, against the V axis.
  let tn = tb.xy * 2.0 - 1.0;
  let dp2p = cross(dp2, ng);
  let dp1p = cross(ng, dp1);
  let T = dp2p * du1.x + dp1p * du2.x;
  let B = dp2p * du1.y + dp1p * du2.y;
  let flip = select(-1.0, 1.0, dot(dp1, dp2p) >= 0.0);
  let inv = flip * inverseSqrt(max(max(dot(T, T), dot(B, B)), 1e-20));
  let nz = sqrt(max(1.0 - dot(tn, tn), 0.05));
  var n = normalize(T * (inv * tn.x) - B * (inv * tn.y) + ng * nz);

  var base = ta.rgb * to_lin(i.col.rgb);
  var rough = clamp(f32(i.mat.x) / 255.0 * tb.b, 0.035, 1.0);
  var metal = clamp(f32(i.mat.y) / 255.0 * tc.g, 0.0, 1.0);
  let occ = tc.r;
  if (kind == M_PAINT) { base *= tint.rgb; }
  if (kind == M_MIRROR) { base = vec3f(0.86); rough = 0.04; metal = 1.0; n = ng; }

  let sun = G.sun_col.rgb * G.sun_col.w;
  let L = G.sun_dir.xyz;
  let ndl = max(dot(n, L), 0.0);
  let ndv = max(dot(n, v), 0.001);
  let h = normalize(L + v);
  let ndh = max(dot(n, h), 0.0);
  let sh = shadow_at(i.wpos + ng * 0.03, max(dot(ng, L), 0.0));
  let height = select(-1.0, i.wpos.y - (insts[i.inst].model[3].y - lb.w), lb.w > 0.0);

  let a = max(rough * rough, 0.02);
  let a2 = a * a;
  let dd = ndh * ndh * (a2 - 1.0) + 1.0;
  let D = a2 / (3.14159 * dd * dd);
  let f0 = mix(vec3f(0.04), base, metal);
  let fres = f0 + (1.0 - f0) * pow(1.0 - max(dot(h, v), 0.0), 5.0);
  let spec = D * fres / (4.0 * max(ndl * ndv, 0.08) + 0.2);

  let sky_amb = mix(G.sky_horizon.rgb, G.sky_zenith.rgb, 0.55) * 1.05 + sun * 0.035;
  let amb = mix(G.ground_amb.rgb * (0.35 + 0.3 * G.sun_col.w * 0.3), sky_amb, n.y * 0.5 + 0.5) * occ;
  let diff = base * (1.0 - metal);
  var c = diff * (sun * ndl * sh + amb) + spec * sun * ndl * sh;

  // Reflection of the surroundings.
  let r = reflect(-v, n);
  let fenv = f0 + (max(vec3f(1.0 - rough), f0) - f0) * pow(1.0 - ndv, 5.0);
  let gloss = (1.0 - rough) * (1.0 - rough);
  let spec_occ = mix(1.0, occ, 0.8);
  c += env(r, i.wpos, height) * fenv * gloss * spec_occ;

  var alpha = 1.0;
  if (kind == M_LEAF) {
    // Foliage: soft wrapped light, sun shining through from behind, no mirror-like sheen.
    let wrap = max((dot(n, L) + 0.45) / 1.45, 0.0);
    let back = pow(max(dot(-v, L), 0.0), 3.0) * 0.55 + 0.12;
    let thru = base * base * 2.2 * back;
    let samb = mix(G.ground_amb.rgb * 0.45, sky_amb, n.y * 0.4 + 0.6) * occ;
    c = base * (sun * wrap * sh + samb) + thru * sun * sh + spec * sun * ndl * sh * 0.25;
    alpha = cut;
  }
  if (kind == M_PAINT || kind == M_COAT) {
    // Clear coat: a mirror-smooth layer over the colour, following the panel and not its grain.
    let cv = max(dot(ng, v), 0.001);
    let fc = 0.04 + 0.96 * pow(1.0 - cv, 5.0);
    let rc = reflect(-v, ng);
    let glint = sun * 26.0 * smoothstep(0.9988, 0.9997, dot(rc, L)) * sh;
    c = c * (1.0 - fc) + (env(rc, i.wpos, height) + glint) * fc * spec_occ;
  }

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

  if (kind == M_GLASS) {
    let f = 0.04 + 0.96 * pow(1.0 - ndv, 5.0);
    let a0 = i.col.a;
    var refl = env(r, i.wpos, height) * f + spec * sun * ndl * sh;
    alpha = clamp(a0 + f * (1.0 - a0), 0.02, 0.97);
    if (own) {
      // From the driver's seat the glass must not get in the way.
      refl *= 0.25;
      alpha = min(alpha, 0.1);
    } else if (!front) {
      refl *= 0.4;
      alpha *= 0.55;
    }
    c = (base * (sun * ndl * sh * 0.3 + amb) * a0 + refl) / alpha;
  } else if (kind == M_LENS) {
    let on = lamp_on(i.inst, code, i.lpos);
    let f = 0.04 + 0.96 * pow(1.0 - ndv, 5.0);
    let power = select(9.0, 14.0, code == 4u);
    c = base * (sun * ndl * sh + amb) * 0.55 + env(r, i.wpos, height) * f + spec * sun * ndl * sh;
    c += base * (0.02 + on * power);
    alpha = clamp(max(i.col.a, 0.78) + on, 0.0, 1.0);
  } else if (kind == M_DISC) {
    // The blur of turning blades: three smeared lobes, denser towards the hub.
    let rr = i.uv.y;
    let lobe = pow(0.5 + 0.5 * cos(i.uv.x * 18.849556), 2.0);
    let nv = abs(dot(ng, v));
    alpha = min(0.34, 0.6 * i.col.a * la.z * (0.55 + 0.45 * lobe) * (1.15 - 0.45 * rr) / max(nv, 0.45));
    alpha *= smoothstep(1.0, 0.94, rr) * smoothstep(0.12, 0.24, rr);
    c = to_lin(i.col.rgb) * (sun * max(L.y, 0.0) * 0.5 + sky_amb);
  } else if (code > 0u && kind != M_MIRROR && kind != M_ROTOR) {
    // Lamps painted into the emission map light up with their channel.
    let on = lamp_on(i.inst, code, i.lpos);
    var glow = mix(lamp_col(code), ta.rgb, 0.3) * 9.0;
    if (code == 7u) { glow = ta.rgb * 1.6; }
    c += glow * tc.b * on;
  }

  let fog = 1.0 - exp(-dist * G.sky_horizon.w);
  c = mix(c, G.fog_col.rgb * SKY_GAIN * (0.85 + 0.15 * (1.0 - night)), fog);
  c = aces(c * G.sky_zenith.w);
  return vec4f(encode(c), alpha);
}
`;
