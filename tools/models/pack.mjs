#!/usr/bin/env node
// Packs vehicle models (glTF binary) into what the game loads at run time:
//
//   web/static/m/<key>.hi.<hash>.bin   full geometry with three levels of detail
//   web/static/m/<key>.lo.<hash>.bin   the coarsest level alone, for parked vehicles
//   web/static/m/<key>.<set><a|b|c><level>.<hash>.avif   texture sets
//   web/src/game/models.gen.json       what belongs to which vehicle
//
// Geometry is converted to the engine's design coordinates (+X right, +Y up, front -Z,
// origin on the ground), quantised, delta coded in byte planes and gzipped. Texture sets
// are repacked into three opaque images so that no alpha channel is needed:
//   a: base colour (sRGB)   b: normal x, normal y, roughness   c: occlusion, metallic, emission
//
// Usage: node pack.mjs configs/police.json [more.json ...]

import fs from 'node:fs/promises';
import path from 'node:path';
import zlib from 'node:zlib';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';
import { MeshoptSimplifier, MeshoptEncoder } from 'meshoptimizer';
import { readGlb, fromTRS, mul, point, normalMatrix, dir3, IDENT } from './glb.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(here, '../../web/static/m');
const MANIFEST = path.join(here, '../../web/src/game/models.gen.json');
const REPORTS = path.join(here, 'reports');

export const LAMP = { none: 0, brake: 1, turn_l: 2, turn_r: 3, head: 4, reverse: 5, beacon: 6, dash: 7 };
export const KIND = { pbr: 0, paint: 1, glass: 2, lens: 3, mirror: 4, rotor: 5, disc: 6, coat: 7, leaf: 8 };
const DEG = Math.PI / 180;

const sha = (buf) => crypto.createHash('sha256').update(buf).digest('hex').slice(0, 10);
const r3 = (v) => v.map((x) => Math.round(x * 1000) / 1000);
const srgb = (x) => Math.round(255 * (x <= 0.0031308 ? x * 12.92 : 1.055 * x ** (1 / 2.4) - 0.055));

// ------------------------------------------------------------------ reading sources

function classify(name, m, cfg) {
  const over = cfg.materials?.[name] || {};
  const blendMode = m.alphaMode === 'BLEND';
  let kind = 'pbr';
  if (/mirror/i.test(name)) kind = 'mirror';
  else if (/lens/i.test(name)) kind = 'lens';
  else if (/glass|visor/i.test(name) || blendMode) kind = 'glass';
  else if (/^M_Paint/i.test(name)) kind = 'paint';
  // Cut-out surfaces (leaves, blossom, far tree cards): alpha-tested, never blended.
  if (m.alphaMode === 'MASK' || /^M_(Leaves|Blossom|Impostor)/i.test(name)) kind = 'leaf';
  kind = over.kind || kind;
  const blend = over.blend ?? (kind === 'glass' || kind === 'lens');
  return { kind, blend, over };
}

/** Rotation about Y (yaw, degrees) then translation, as a design-space matrix. */
function placement(t) {
  if (!t) return IDENT;
  const yaw = ((t.yaw || 0) * DEG) / 2;
  const pitch = ((t.pitch || 0) * DEG) / 2;
  const qy = [0, Math.sin(yaw), 0, Math.cos(yaw)];
  const qx = [Math.sin(pitch), 0, 0, Math.cos(pitch)];
  const q = [
    qy[3] * qx[0] + qy[0] * qx[3] + qy[1] * qx[2] - qy[2] * qx[1],
    qy[3] * qx[1] - qy[0] * qx[2] + qy[1] * qx[3] + qy[2] * qx[0],
    qy[3] * qx[2] + qy[0] * qx[1] - qy[1] * qx[0] + qy[2] * qx[3],
    qy[3] * qx[3] - qy[0] * qx[0] - qy[1] * qx[1] - qy[2] * qx[2],
  ];
  const s = t.scale ?? 1;
  return fromTRS(t.at || [0, 0, 0], q, [s, s, s]);
}

/**
 * Reads every mesh primitive of a source into design coordinates.
 * glTF models face +Z with +X on their left; the engine faces -Z with +X on the right.
 */
async function readSource(src, cfg, sets) {
  const file = path.resolve(here, src.file);
  const glb = readGlb(new Uint8Array(await fs.readFile(file)));
  const j = glb.json;
  // Sources built in another convention say so: "raw" keeps the axes as they are.
  const flip = src.raw ? IDENT : [-1, 0, 0, 0, 0, 1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1];
  const place = placement(src.place);
  const prims = [];
  const wheels = [];
  for (let ni = 0; ni < j.nodes.length; ni++) {
    const node = j.nodes[ni];
    if (node.mesh === undefined || !glb.world[ni]) continue;
    if (src.only && !new RegExp(src.only).test(node.name || '')) continue;
    if (src.skip && new RegExp(src.skip).test(node.name || '')) continue;
    const world = mul(place, mul(flip, glb.world[ni]));
    const nm = normalMatrix(world);
    const name = node.name || `node${ni}`;
    // Models that bring their own levels of detail name them by node.
    const lodLevel = cfg.lodNodes ? cfg.lodNodes.findIndex((re) => new RegExp(re).test(name)) : undefined;
    if (lodLevel === -1) continue;
    const isWheel = !src.part && /^Wheel_/i.test(name);
    const isSteer = !src.part && /^Steering/i.test(name);
    const centre = point(world, [0, 0, 0]);
    let steerFrame = null;
    if (isSteer) {
      // Local +Y of the node is the column axis, pointing at the driver.
      const axis = norm(dir3(nm, [0, 1, 0]));
      const x = [1, 0, 0];
      const z = norm(cross(x, axis));
      const y = axis;
      const x2 = norm(cross(y, z));
      steerFrame = { c: centre, x: x2, y, z, tilt: Math.atan2(axis[1], axis[2]) };
    }
    const mesh = j.meshes[node.mesh];
    const list = [];
    for (const p of mesh.primitives) {
      if ((p.mode ?? 4) !== 4 || p.attributes.POSITION === undefined) continue;
      const pos = glb.accessor(p.attributes.POSITION);
      const n = pos.length / 3;
      const nrm = p.attributes.NORMAL !== undefined ? glb.accessor(p.attributes.NORMAL) : null;
      const uv = p.attributes.TEXCOORD_0 !== undefined ? glb.accessor(p.attributes.TEXCOORD_0) : new Float32Array(n * 2);
      const idx = Uint32Array.from(p.indices !== undefined ? glb.accessor(p.indices, true) : { length: n }, p.indices !== undefined ? undefined : (_, i) => i);
      const m = j.materials?.[p.material] || {};
      const mname = m.name || `mat${p.material}`;
      const pbr = m.pbrMetallicRoughness || {};
      const cls = classify(mname, m, cfg);
      // World transform, then (for wheels and the steering wheel) their own frame.
      const P = new Float32Array(n * 3);
      const N = new Float32Array(n * 3);
      for (let i = 0; i < n; i++) {
        let q = point(world, [pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]]);
        let d = nrm ? norm(dir3(nm, [nrm[i * 3], nrm[i * 3 + 1], nrm[i * 3 + 2]])) : [0, 1, 0];
        if (isWheel) q = [q[0] - centre[0], q[1] - centre[1], q[2] - centre[2]];
        if (steerFrame) {
          const r = [q[0] - centre[0], q[1] - centre[1], q[2] - centre[2]];
          q = [dot(r, steerFrame.x), dot(r, steerFrame.y), dot(r, steerFrame.z)];
          d = [dot(d, steerFrame.x), dot(d, steerFrame.y), dot(d, steerFrame.z)];
        }
        P.set(q, i * 3);
        N.set(d, i * 3);
      }
      if (src.mirror) {
        // A mirror image front to back (the aft rotor of a tandem helicopter): the winding turns over.
        for (let i = 0; i < n; i++) {
          P[i * 3 + 2] = -P[i * 3 + 2];
          N[i * 3 + 2] = -N[i * 3 + 2];
        }
        for (let i = 0; i + 2 < idx.length; i += 3) {
          const t = idx[i + 1];
          idx[i + 1] = idx[i + 2];
          idx[i + 2] = t;
        }
      }
      if (!nrm) flatNormals(P, idx, N);
      const images = [
        glb.textureImage(pbr.baseColorTexture),
        glb.textureImage(m.normalTexture),
        glb.textureImage(pbr.metallicRoughnessTexture),
        glb.textureImage(m.occlusionTexture),
        glb.textureImage(m.emissiveTexture),
      ];
      let set = -1;
      if (images.some((i) => i >= 0)) {
        const id = `${file}:${images.join(',')}`;
        set = sets.findIndex((s) => s.id === id);
        if (set < 0) {
          set = sets.length;
          sets.push({ id, glb, images, name: mname.replace(/^M_/, '').toLowerCase() });
        }
        if (cls.kind === 'leaf') sets[set].cut = true;
      }
      const f = pbr.baseColorFactor || [1, 1, 1, 1];
      const ef = m.emissiveFactor || [0, 0, 0];
      const emissive = Math.max(...ef) > 0.01 && images[4] < 0;
      list.push({
        node: name,
        mat: mname,
        lodLevel,
        kind: cls.kind,
        blend: cls.blend,
        two: cls.over.two ?? m.doubleSided ?? false,
        lamp: cls.over.lamp ? LAMP[cls.over.lamp] : 0,
        set,
        hasEmissiveTex: images[4] >= 0,
        // Untextured lamp materials glow in their own colour.
        selfLit: emissive,
        col: emissive ? [srgb(ef[0]), srgb(ef[1]), srgb(ef[2]), 255] : [srgb(f[0]), srgb(f[1]), srgb(f[2]), Math.round(f[3] * 255)],
        rough: cls.over.rough ?? pbr.roughnessFactor ?? 1,
        metal: cls.over.metal ?? pbr.metallicFactor ?? 1,
        pos: P,
        nrm: N,
        uv,
        idx,
      });
    }
    if (isWheel) wheels.push({ name, centre, prims: list });
    else if (isSteer) prims.push(...list.map((p) => ({ ...p, part: 'steer', steerFrame })));
    else prims.push(...list.map((p) => ({ ...p, part: src.part || (p.blend ? 'glass' : 'body') })));
  }
  return { prims, wheels };
}

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
function norm(v) {
  const l = Math.hypot(v[0], v[1], v[2]) || 1;
  return [v[0] / l, v[1] / l, v[2] / l];
}

function flatNormals(P, idx, N) {
  N.fill(0);
  for (let t = 0; t < idx.length; t += 3) {
    const [a, b, c] = [idx[t], idx[t + 1], idx[t + 2]].map((i) => [P[i * 3], P[i * 3 + 1], P[i * 3 + 2]]);
    const n = cross([b[0] - a[0], b[1] - a[1], b[2] - a[2]], [c[0] - a[0], c[1] - a[1], c[2] - a[2]]);
    for (const i of [idx[t], idx[t + 1], idx[t + 2]]) {
      N[i * 3] += n[0];
      N[i * 3 + 1] += n[1];
      N[i * 3 + 2] += n[2];
    }
  }
  for (let i = 0; i < N.length; i += 3) N.set(norm([N[i], N[i + 1], N[i + 2]]), i);
}

function bbox(P, from = 0, to = P.length / 3) {
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (let i = from; i < to; i++) {
    for (let c = 0; c < 3; c++) {
      const v = P[i * 3 + c];
      if (v < min[c]) min[c] = v;
      if (v > max[c]) max[c] = v;
    }
  }
  return { min, max };
}

/** Connected pieces of a primitive (vertices welded by position). */
function islands(prim) {
  const { pos, idx } = prim;
  const n = pos.length / 3;
  const weld = new Map();
  const rep = new Uint32Array(n);
  for (let i = 0; i < n; i++) {
    const k = `${Math.round(pos[i * 3] * 5000)},${Math.round(pos[i * 3 + 1] * 5000)},${Math.round(pos[i * 3 + 2] * 5000)}`;
    if (!weld.has(k)) weld.set(k, i);
    rep[i] = weld.get(k);
  }
  const parent = Uint32Array.from({ length: n }, (_, i) => i);
  const find = (a) => {
    while (parent[a] !== a) {
      parent[a] = parent[parent[a]];
      a = parent[a];
    }
    return a;
  };
  for (let t = 0; t < idx.length; t += 3) {
    const a = find(rep[idx[t]]);
    const b = find(rep[idx[t + 1]]);
    const c = find(rep[idx[t + 2]]);
    parent[b] = a;
    parent[find(c)] = a;
  }
  const out = new Map();
  for (let t = 0; t < idx.length; t += 3) {
    const root = find(rep[idx[t]]);
    if (!out.has(root)) out.set(root, { tris: [], verts: new Set() });
    const isl = out.get(root);
    isl.tris.push(t);
    isl.verts.add(idx[t]).add(idx[t + 1]).add(idx[t + 2]);
  }
  return [...out.values()].map((isl) => {
    const min = [Infinity, Infinity, Infinity];
    const max = [-Infinity, -Infinity, -Infinity];
    for (const i of isl.verts) {
      for (let c = 0; c < 3; c++) {
        min[c] = Math.min(min[c], pos[i * 3 + c]);
        max[c] = Math.max(max[c], pos[i * 3 + c]);
      }
    }
    return { ...isl, min, max, c: [0, 1, 2].map((c) => (min[c] + max[c]) / 2) };
  });
}

const inBox = (p, r) => (!r.min || p.every((v, c) => v >= r.min[c])) && (!r.max || p.every((v, c) => v <= r.max[c]));

// ------------------------------------------------------------------ grouping

/** Merges primitives that can share a draw call. */
function buildGroups(prims) {
  const groups = new Map();
  for (const p of prims) {
    const cut = p.kind === 'leaf';
    const key = `${p.part}|${p.set}|${p.blend ? 1 : 0}|${p.two ? 1 : 0}|${cut ? 1 : 0}|${p.lodLevel ?? ''}`;
    if (!groups.has(key)) groups.set(key, { part: p.part, set: p.set, blend: p.blend, two: p.two, cut, lodLevel: p.lodLevel, prims: [] });
    groups.get(key).prims.push(p);
  }
  const order = ['body', 'glass', 'wheel_f', 'wheel_r', 'wheel_i', 'steer'];
  return [...groups.values()]
    .sort((a, b) => order.indexOf(a.part) - order.indexOf(b.part) || a.set - b.set)
    .map((g) => {
      const nv = g.prims.reduce((s, p) => s + p.pos.length / 3, 0);
      const ni = g.prims.reduce((s, p) => s + p.idx.length, 0);
      const out = { part: g.part, set: g.set, blend: g.blend, two: g.two, cut: g.cut, lodLevel: g.lodLevel, pos: new Float32Array(nv * 3), nrm: new Float32Array(nv * 3), uv: new Float32Array(nv * 2), col: new Uint8Array(nv * 4), mat: new Uint8Array(nv * 4), idx: new Uint32Array(ni) };
      let v = 0;
      let i = 0;
      for (const p of g.prims) {
        const n = p.pos.length / 3;
        out.pos.set(p.pos, v * 3);
        out.nrm.set(p.nrm, v * 3);
        out.uv.set(p.uv, v * 2);
        for (let k = 0; k < n; k++) {
          out.col.set(p.vcol ? p.vcol.subarray(k * 4, k * 4 + 4) : p.col, (v + k) * 4);
          out.mat[(v + k) * 4] = Math.round(Math.min(1, Math.max(0, p.rough)) * 255);
          out.mat[(v + k) * 4 + 1] = Math.round(Math.min(1, Math.max(0, p.metal)) * 255);
          out.mat[(v + k) * 4 + 2] = p.vlamp ? p.vlamp[k] : p.lamp;
          out.mat[(v + k) * 4 + 3] = KIND[p.kind];
        }
        for (let k = 0; k < p.idx.length; k++) out.idx[i + k] = p.idx[k] + v;
        v += n;
        i += p.idx.length;
      }
      return out;
    });
}

/** Three levels of detail on one vertex buffer, ordered for the vertex cache. */
function buildLods(g) {
  const tris = g.idx.length / 3;
  let lod1 = g.idx;
  let lod2 = g.idx;
  if (g.lodLevel !== undefined) {
    // A level the model brings itself: drawn at that level only.
    lod1 = g.lodLevel === 1 ? g.idx : new Uint32Array(0);
    lod2 = g.lodLevel === 2 ? g.idx : new Uint32Array(0);
  } else if (tris > 400) {
    [lod1] = MeshoptSimplifier.simplify(g.idx, g.pos, 3, Math.floor(tris * 0.38) * 3, 0.008, ['ErrorAbsolute']);
    [lod2] = MeshoptSimplifier.simplify(lod1, g.pos, 3, Math.floor(tris * 0.1) * 3, 0.05, ['ErrorAbsolute', 'Prune']);
  }
  const lod0 = g.idx.slice();
  const [remap, unique] = MeshoptEncoder.reorderMesh(lod0, true, false);
  const apply = (src, stride, Ctor) => {
    const out = new Ctor(unique * stride);
    for (let i = 0; i < remap.length; i++) {
      if (remap[i] === 0xffffffff) continue;
      for (let c = 0; c < stride; c++) out[remap[i] * stride + c] = src[i * stride + c];
    }
    return out;
  };
  const re = (l) => (l === g.idx ? lod0 : l.map((i) => remap[i]));
  const first = g.lodLevel !== undefined && g.lodLevel !== 0 ? new Uint32Array(0) : lod0;
  if (g.lodLevel !== undefined) {
    return {
      ...g,
      pos: apply(g.pos, 3, Float32Array),
      nrm: apply(g.nrm, 3, Float32Array),
      uv: apply(g.uv, 2, Float32Array),
      col: apply(g.col, 4, Uint8Array),
      mat: apply(g.mat, 4, Uint8Array),
      idx: undefined,
      lods: [first, g.lodLevel === 1 ? lod0 : lod1, g.lodLevel === 2 ? lod0 : lod2],
    };
  }
  return {
    ...g,
    pos: apply(g.pos, 3, Float32Array),
    nrm: apply(g.nrm, 3, Float32Array),
    uv: apply(g.uv, 2, Float32Array),
    col: apply(g.col, 4, Uint8Array),
    mat: apply(g.mat, 4, Uint8Array),
    idx: undefined,
    lods: [lod0, re(lod1), re(lod2)],
  };
}

/** The coarsest level on its own, with only the vertices it needs. */
function coarse(g) {
  const src = g.lods[2];
  const map = new Map();
  const idx = new Uint32Array(src.length);
  for (let i = 0; i < src.length; i++) {
    if (!map.has(src[i])) map.set(src[i], map.size);
    idx[i] = map.get(src[i]);
  }
  const take = (a, stride, Ctor) => {
    const out = new Ctor(map.size * stride);
    for (const [from, to] of map) for (let c = 0; c < stride; c++) out[to * stride + c] = a[from * stride + c];
    return out;
  };
  return { ...g, pos: take(g.pos, 3, Float32Array), nrm: take(g.nrm, 3, Float32Array), uv: take(g.uv, 2, Float32Array), col: take(g.col, 4, Uint8Array), mat: take(g.mat, 4, Uint8Array), lods: [idx] };
}

// ------------------------------------------------------------------ writing geometry

function planes16(a, stride) {
  const n = a.length / stride;
  const out = new Uint8Array(a.length * 2);
  let o = 0;
  for (let c = 0; c < stride; c++) {
    for (let half = 0; half < 2; half++) {
      let prev = 0;
      for (let i = 0; i < n; i++) {
        const v = a[i * stride + c];
        const d = (v - prev) & 0xffff;
        prev = v;
        out[o++] = half ? d >> 8 : d & 255;
      }
    }
  }
  return out;
}

function planes8(a, stride) {
  const n = a.length / stride;
  const out = new Uint8Array(a.length);
  let o = 0;
  for (let c = 0; c < stride; c++) {
    let prev = 0;
    for (let i = 0; i < n; i++) {
      const v = a[i * stride + c];
      out[o++] = (v - prev) & 255;
      prev = v;
    }
  }
  return out;
}

function planes32(a) {
  const n = a.length;
  const out = new Uint8Array(n * 4);
  const z = new Uint32Array(n);
  let prev = 0;
  for (let i = 0; i < n; i++) {
    const d = a[i] - prev;
    prev = a[i];
    z[i] = ((d << 1) ^ (d >> 31)) >>> 0;
  }
  for (let b = 0; b < 4; b++) for (let i = 0; i < n; i++) out[b * n + i] = (z[i] >>> (b * 8)) & 255;
  return out;
}

function oct(n) {
  const s = Math.abs(n[0]) + Math.abs(n[1]) + Math.abs(n[2]) || 1;
  let x = n[0] / s;
  let y = n[1] / s;
  if (n[2] < 0) {
    const ox = (1 - Math.abs(y)) * (x >= 0 ? 1 : -1);
    const oy = (1 - Math.abs(x)) * (y >= 0 ? 1 : -1);
    x = ox;
    y = oy;
  }
  return [Math.round((x * 0.5 + 0.5) * 65535), Math.round((y * 0.5 + 0.5) * 65535)];
}

function writeGeometry(key, tier, groups, alias) {
  const nv = groups.reduce((s, g) => s + g.pos.length / 3, 0);
  const ni = groups.reduce((s, g) => s + g.lods.reduce((t, l, k) => t + (k > 0 && l === g.lods[k - 1] ? 0 : l.length), 0), 0);
  const pos = new Uint16Array(nv * 3);
  const nrm = new Uint16Array(nv * 2);
  const uv = new Uint16Array(nv * 2);
  const col = new Uint8Array(nv * 4);
  const mat = new Uint8Array(nv * 4);
  const idx = new Uint32Array(ni);
  const head = { v: 1, key, tier, nv, ni, alias, groups: [] };
  let v = 0;
  let i = 0;
  for (const g of groups) {
    const n = g.pos.length / 3;
    const b = bbox(g.pos);
    const ps = [0, 1, 2].map((c) => (b.max[c] - b.min[c]) / 65535 || 1e-9);
    let u0 = Infinity, u1 = -Infinity, v0 = Infinity, v1 = -Infinity;
    for (let k = 0; k < n; k++) {
      u0 = Math.min(u0, g.uv[k * 2]);
      u1 = Math.max(u1, g.uv[k * 2]);
      v0 = Math.min(v0, g.uv[k * 2 + 1]);
      v1 = Math.max(v1, g.uv[k * 2 + 1]);
    }
    const us = [(u1 - u0) / 65535 || 1e-9, (v1 - v0) / 65535 || 1e-9];
    for (let k = 0; k < n; k++) {
      for (let c = 0; c < 3; c++) pos[(v + k) * 3 + c] = Math.round((g.pos[k * 3 + c] - b.min[c]) / ps[c]);
      nrm.set(oct([g.nrm[k * 3], g.nrm[k * 3 + 1], g.nrm[k * 3 + 2]]), (v + k) * 2);
      uv[(v + k) * 2] = Math.round((g.uv[k * 2] - u0) / us[0]);
      uv[(v + k) * 2 + 1] = Math.round((g.uv[k * 2 + 1] - v0) / us[1]);
    }
    col.set(g.col, v * 4);
    mat.set(g.mat, v * 4);
    const lods = [];
    g.lods.forEach((l, k) => {
      if (k > 0 && l === g.lods[k - 1]) {
        lods.push(lods[k - 1]);
        return;
      }
      idx.set(l, i);
      lods.push([i, l.length]);
      i += l.length;
    });
    head.groups.push({
      part: g.part,
      set: g.set,
      blend: g.blend,
      two: g.two,
      cut: g.cut || undefined,
      v: [v, n],
      l: lods,
      pq: [...b.min, ...ps].map((x) => Number(x.toPrecision(9))),
      uq: [u0, v0, ...us].map((x) => Number(x.toPrecision(9))),
    });
    v += n;
  }
  const json = Buffer.from(JSON.stringify(head));
  const pad = (4 - (json.length % 4)) % 4;
  const len = Buffer.alloc(4);
  len.writeUInt32LE(json.length + pad);
  const raw = Buffer.concat([len, json, Buffer.alloc(pad, 0x20), planes16(pos, 3), planes16(nrm, 2), planes16(uv, 2), planes8(col, 4), planes8(mat, 4), planes32(idx)]);
  return zlib.gzipSync(raw, { level: 9 });
}

// ------------------------------------------------------------------ textures

async function rgb(buf, w, h) {
  return sharp(buf).removeAlpha().toColourspace('srgb').resize(w, h, { fit: 'fill', kernel: 'lanczos3' }).raw().toBuffer();
}

async function alphaOf(buf, w, h) {
  return sharp(buf).ensureAlpha().extractChannel(3).resize(w, h, { fit: 'fill', kernel: 'lanczos3' }).raw().toBuffer();
}

async function levelsOf(w, h, floor = 256) {
  const out = [];
  while (true) {
    out.push([w, h]);
    if (Math.max(w, h) <= floor) break;
    w = Math.max(1, w >> 1);
    h = Math.max(1, h >> 1);
  }
  return out;
}

async function packTextures(key, sets, files, cfg) {
  const out = [];
  for (let si = 0; si < sets.length; si++) {
    const s = sets[si];
    const [base, normal, mr, occ, emis] = s.images.map((i) => (i >= 0 ? Buffer.from(s.glb.image(i)) : null));
    const entry = { name: s.name, a: [], b: [], c: [] };
    const emit = async (slot, raw, w, h, quality, level) => {
      const avif = await sharp(raw, { raw: { width: w, height: h, channels: 3 } }).avif({ quality, effort: cfg.effort ?? 6, chromaSubsampling: '4:4:4' }).toBuffer();
      const name = `${key}.${si}${slot}${level}.${sha(avif)}.avif`;
      files.set(name, avif);
      entry[slot].push([w, h, name]);
    };
    if (base) {
      const m = await sharp(base).metadata();
      const cap = cfg.maxTexture ?? 2048;
      const k = Math.min(1, cap / Math.max(m.width, m.height));
      const lv = await levelsOf(Math.round(m.width * k), Math.round(m.height * k));
      for (let l = 0; l < lv.length; l++) await emit('a', await rgb(base, ...lv[l]), ...lv[l], 68, l);
    }
    if (normal || mr) {
      const m = await sharp(normal || mr).metadata();
      const lv = await levelsOf(m.width, m.height);
      for (let l = 0; l < lv.length; l++) {
        const [w, h] = lv[l];
        const n = normal ? await rgb(normal, w, h) : null;
        const r = mr ? await rgb(mr, w, h) : null;
        const raw = Buffer.alloc(w * h * 3);
        for (let p = 0; p < w * h; p++) {
          raw[p * 3] = n ? n[p * 3] : 128;
          raw[p * 3 + 1] = n ? n[p * 3 + 1] : 128;
          raw[p * 3 + 2] = r ? r[p * 3 + 1] : 255;
        }
        await emit('b', raw, w, h, 74, l);
      }
    }
    // Cut-out sets keep the base colour's alpha where the emission would go.
    const cutAlpha = s.cut && base ? base : null;
    if (occ || mr || emis || cutAlpha) {
      const m = await sharp(cutAlpha || occ || mr || emis).metadata();
      const cap = cfg.maxTexture ?? 2048;
      const k = cutAlpha ? Math.min(1, cap / Math.max(m.width, m.height)) : 1;
      const lv = await levelsOf(Math.round(m.width * k), Math.round(m.height * k));
      for (let l = 0; l < lv.length; l++) {
        const [w, h] = lv[l];
        const o = occ ? await rgb(occ, w, h) : null;
        const r = mr ? await rgb(mr, w, h) : null;
        const e = emis && !cutAlpha ? await rgb(emis, w, h) : null;
        const a = cutAlpha ? await alphaOf(cutAlpha, w, h) : null;
        const raw = Buffer.alloc(w * h * 3);
        for (let p = 0; p < w * h; p++) {
          raw[p * 3] = o ? o[p * 3] : 255;
          raw[p * 3 + 1] = r ? r[p * 3 + 2] : 255;
          raw[p * 3 + 2] = a ? a[p] : e ? Math.max(e[p * 3], e[p * 3 + 1], e[p * 3 + 2]) : 0;
        }
        await emit('c', raw, w, h, cutAlpha ? 84 : 66, l);
      }
    }
    out.push(entry);
  }
  return out;
}

// ------------------------------------------------------------------ per-model steps

/** Lamp codes for lens pieces and for geometry that glows through an emission map. */
function assignLamps(prims, cfg, dims, report) {
  const rules = cfg.lamps || [];
  report.lamps = [];
  for (const p of prims) {
    if (p.part === 'steer' || p.part.startsWith('wheel')) continue;
    const n = p.pos.length / 3;
    if (p.kind === 'lens' || p.selfLit) {
      p.vlamp = new Uint8Array(n);
      for (const isl of islands(p)) {
        const rule = rules.find((r) => (!r.mat || new RegExp(r.mat).test(p.mat)) && inBox(isl.c, r));
        let lamp;
        if (rule) lamp = LAMP[rule.lamp];
        else if (/amber/i.test(p.mat)) lamp = isl.c[0] < 0 ? LAMP.turn_l : LAMP.turn_r;
        else if (/red/i.test(p.mat)) lamp = isl.c[1] > dims.beaconY ? LAMP.beacon : LAMP.brake;
        else if (/clear|white/i.test(p.mat)) lamp = isl.c[2] < dims.midZ ? LAMP.head : LAMP.reverse;
        else lamp = p.lamp;
        for (const v of isl.verts) p.vlamp[v] = lamp;
        report.lamps.push({ mat: p.mat, lamp: Object.keys(LAMP)[lamp], tris: isl.tris.length, c: r3(isl.c), min: r3(isl.min), max: r3(isl.max) });
      }
      if (p.selfLit && p.kind === 'pbr') p.kind = 'lens';
    } else if (p.hasEmissiveTex) {
      p.vlamp = new Uint8Array(n);
      const zones = cfg.zones || [];
      for (let i = 0; i < n; i++) {
        const q = [p.pos[i * 3], p.pos[i * 3 + 1], p.pos[i * 3 + 2]];
        const z = zones.find((r) => inBox(q, r));
        p.vlamp[i] = z ? LAMP[z.lamp] : q[1] > dims.beaconY ? LAMP.beacon : q[2] < dims.midZ ? LAMP.head : LAMP.brake;
      }
    }
  }
}

/** Mirror faces sample the mirror views: planar UVs across each face, view index in the lamp byte. */
function mapMirrors(prims, report) {
  report.mirrors = [];
  for (const p of prims) {
    if (p.kind !== 'mirror') continue;
    const n = p.pos.length / 3;
    p.vlamp = new Uint8Array(n);
    p.uv = new Float32Array(n * 2);
    for (const isl of islands(p)) {
      let nn = [0, 0, 0];
      for (const v of isl.verts) nn = [nn[0] + p.nrm[v * 3], nn[1] + p.nrm[v * 3 + 1], nn[2] + p.nrm[v * 3 + 2]];
      nn = norm(nn);
      const right = norm(cross([0, 1, 0], nn));
      const up = norm(cross(nn, right));
      let [u0, u1, v0, v1] = [Infinity, -Infinity, Infinity, -Infinity];
      for (const v of isl.verts) {
        const q = [p.pos[v * 3], p.pos[v * 3 + 1], p.pos[v * 3 + 2]];
        u0 = Math.min(u0, dot(q, right));
        u1 = Math.max(u1, dot(q, right));
        v0 = Math.min(v0, dot(q, up));
        v1 = Math.max(v1, dot(q, up));
      }
      const view = Math.abs(isl.c[0]) < 0.3 ? 0 : isl.c[0] < 0 ? 1 : 2;
      for (const v of isl.verts) {
        const q = [p.pos[v * 3], p.pos[v * 3 + 1], p.pos[v * 3 + 2]];
        p.uv[v * 2] = (dot(q, right) - u0) / (u1 - u0 || 1);
        p.uv[v * 2 + 1] = 1 - (dot(q, up) - v0) / (v1 - v0 || 1);
        p.vlamp[v] = view;
      }
      report.mirrors.push({ view, c: r3(isl.c), w: +(u1 - u0).toFixed(3), h: +(v1 - v0).toFixed(3), n: r3(nn) });
    }
  }
}

/** A mirror face for models that come without one. Faces +Z (rearwards) before its yaw. */
function mirrorQuad(m) {
  const { c, hw, hh, view } = m;
  const yaw = (m.yaw || 0) * DEG;
  const pitch = (m.pitch || 0) * DEG;
  const right = [Math.cos(yaw), 0, -Math.sin(yaw)];
  const nn = [Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch)];
  const up = norm(cross(nn, right));
  const at = (a, b) => [c[0] + right[0] * a + up[0] * b, c[1] + right[1] * a + up[1] * b, c[2] + right[2] * a + up[2] * b];
  const pos = new Float32Array([...at(-hw, -hh), ...at(hw, -hh), ...at(hw, hh), ...at(-hw, hh)]);
  return {
    node: 'mirror', mat: 'M_mirror', part: 'body', kind: 'mirror', blend: false, two: false, lamp: view, set: -1,
    col: [230, 230, 230, 255], rough: 0.05, metal: 1,
    pos, nrm: new Float32Array([...nn, ...nn, ...nn, ...nn]), uv: new Float32Array([0, 1, 1, 1, 1, 0, 0, 0]), idx: new Uint32Array([0, 1, 2, 0, 2, 3]),
  };
}

/** Moves the triangles of the cabin's steering wheel into a part of their own. */
function cutSteering(prims, cut, report) {
  const c = cut.c;
  const tilt = cut.tilt * DEG;
  const axis = [0, Math.sin(tilt), Math.cos(tilt)];
  const x = [1, 0, 0];
  const z = norm(cross(x, axis));
  const inside = (q) => {
    const r = [q[0] - c[0], q[1] - c[1], q[2] - c[2]];
    const along = dot(r, axis);
    const radial = Math.hypot(dot(r, x), dot(r, z));
    return along >= -(cut.back ?? 0.06) && along <= (cut.front ?? 0.08) && radial <= cut.r;
  };
  const out = [];
  let moved = 0;
  for (const p of prims) {
    if (p.part !== 'body' || (cut.mat && !new RegExp(cut.mat).test(p.mat))) continue;
    const keep = [];
    const take = [];
    for (const isl of islands(p)) {
      const all = [...isl.verts].every((v) => inside([p.pos[v * 3], p.pos[v * 3 + 1], p.pos[v * 3 + 2]]));
      for (const t of isl.tris) (all ? take : keep).push(p.idx[t], p.idx[t + 1], p.idx[t + 2]);
    }
    if (!take.length) continue;
    moved += take.length / 3;
    const n = p.pos.length / 3;
    const P = new Float32Array(n * 3);
    const N = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      const r = [p.pos[i * 3] - c[0], p.pos[i * 3 + 1] - c[1], p.pos[i * 3 + 2] - c[2]];
      const d = [p.nrm[i * 3], p.nrm[i * 3 + 1], p.nrm[i * 3 + 2]];
      P.set([dot(r, x), dot(r, axis), dot(r, z)], i * 3);
      N.set([dot(d, x), dot(d, axis), dot(d, z)], i * 3);
    }
    out.push(compact({ ...p, part: 'steer', pos: P, nrm: N, idx: new Uint32Array(take) }));
    p.idx = new Uint32Array(keep);
  }
  report.steerCut = { tris: moved };
  return out;
}

/** Drops vertices a primitive no longer uses. */
function compact(p) {
  const map = new Map();
  const idx = p.idx.map((i) => {
    if (!map.has(i)) map.set(i, map.size);
    return map.get(i);
  });
  const take = (a, stride) => {
    if (!a) return a;
    const out = new a.constructor(map.size * stride);
    for (const [from, to] of map) for (let c = 0; c < stride; c++) out[to * stride + c] = a[from * stride + c];
    return out;
  };
  return { ...p, pos: take(p.pos, 3), nrm: take(p.nrm, 3), uv: take(p.uv, 2), vlamp: take(p.vlamp, 1), vcol: take(p.vcol, 4), idx };
}

function shift(prims, dz, dx = 0) {
  for (const p of prims) {
    if (p.part === 'steer' || p.part.startsWith('wheel')) continue;
    for (let i = 0; i < p.pos.length; i += 3) {
      p.pos[i] += dx;
      p.pos[i + 2] += dz;
    }
  }
}

async function packModel(configFile) {
  const cfg = JSON.parse(await fs.readFile(configFile, 'utf8'));
  const key = cfg.key;
  const report = { key };
  const sets = [];
  const prims = [];
  const wheels = [];
  for (const src of cfg.sources) {
    const r = await readSource(src, cfg, sets);
    prims.push(...r.prims);
    wheels.push(...r.wheels);
  }

  // --- Wheels: axles, the origin along the length, and one mesh per kind of wheel.
  let dz = cfg.origin?.z ?? 0;
  if (wheels.length) {
    const zs = [...new Set(wheels.map((w) => Math.round(w.centre[2] * 50) / 50))].sort((a, b) => a - b);
    const axles = zs.map((z) => wheels.filter((w) => Math.abs(w.centre[2] - z) < 0.03));
    const zf = Math.min(...wheels.map((w) => w.centre[2]));
    const zr = Math.max(...wheels.map((w) => w.centre[2]));
    if (cfg.origin?.axle0 !== undefined) dz = cfg.origin.axle0 - zf;
    else if (cfg.origin?.z === undefined) dz = -(zf + zr) / 2;
    const dx = -wheels.reduce((s, w) => s + w.centre[0], 0) / wheels.length;
    shift(prims, dz, Math.abs(dx) > 0.002 ? dx : 0);
    const rightOf = (ax) => ax.filter((w) => w.centre[0] > 0).sort((a, b) => b.centre[0] - a.centre[0]);
    const size = (w) => {
      let r = 0, x0 = Infinity, x1 = -Infinity;
      for (const p of w.prims) {
        for (let i = 0; i < p.pos.length; i += 3) {
          r = Math.max(r, Math.hypot(p.pos[i + 1], p.pos[i + 2]));
          x0 = Math.min(x0, p.pos[i]);
          x1 = Math.max(x1, p.pos[i]);
        }
      }
      return { r, w: x1 - x0, x0, x1 };
    };
    report.axles = axles.map((ax) => {
      const right = rightOf(ax);
      const s = size(right[0]);
      return {
        z: +(right[0].centre[2] + dz).toFixed(3),
        track: +(right[0].centre[0] * 2).toFixed(3),
        dual: right.length > 1,
        gap: right.length > 1 ? +(right[0].centre[0] - right[1].centre[0]).toFixed(3) : 0,
        y: +right[0].centre[1].toFixed(3),
        r: +s.r.toFixed(3),
        w: +s.w.toFixed(3),
        out: +s.x1.toFixed(3),
        names: ax.map((w) => w.name),
      };
    });
    const front = rightOf(axles[0])[0];
    const rear = rightOf(axles[axles.length - 1]);
    const use = (w, part) => prims.push(...w.prims.map((p) => ({ ...p, part, blend: false })));
    use(front, 'wheel_f');
    report.alias = {};
    const same = (a, b) => a.prims.length === b.prims.length && a.prims.every((p, i) => p.pos.length === b.prims[i].pos.length && Math.abs(p.pos[0] - b.prims[i].pos[0]) < 1e-4 && Math.abs(p.pos[7] - b.prims[i].pos[7]) < 1e-4);
    if (same(front, rear[0])) report.alias.wheel_r = 'wheel_f';
    else use(rear[0], 'wheel_r');
    if (rear.length > 1) {
      if (same(rear[0], rear[1])) report.alias.wheel_i = report.alias.wheel_r ? 'wheel_f' : 'wheel_r';
      else use(rear[1], 'wheel_i');
    } else report.alias.wheel_i = report.alias.wheel_r ? 'wheel_f' : 'wheel_r';
  } else if (dz) shift(prims, dz);

  // --- Dimensions.
  const body = prims.filter((p) => p.part === 'body' || p.part === 'glass');
  const all = { min: [Infinity, Infinity, Infinity], max: [-Infinity, -Infinity, -Infinity] };
  for (const p of body) {
    const b = bbox(p.pos);
    for (let c = 0; c < 3; c++) {
      all.min[c] = Math.min(all.min[c], b.min[c]);
      all.max[c] = Math.max(all.max[c], b.max[c]);
    }
  }
  report.bounds = { min: r3(all.min), max: r3(all.max) };
  report.size = { len: +(all.max[2] - all.min[2]).toFixed(3), width: +(all.max[0] - all.min[0]).toFixed(3), height: +all.max[1].toFixed(3), front: +all.min[2].toFixed(3), rear: +all.max[2].toFixed(3) };
  const dims = { beaconY: cfg.beaconY ?? all.max[1] * 0.82, midZ: (all.min[2] + all.max[2]) / 2 };

  const steer = prims.find((p) => p.steerFrame);
  if (steer) {
    const f = steer.steerFrame;
    report.steering = { pos: r3([f.c[0], f.c[1], f.c[2] + dz]), tiltDeg: +(f.tilt / DEG).toFixed(1) };
  }
  if (cfg.steerCut) prims.push(...cutSteering(prims, cfg.steerCut, report));
  for (const m of cfg.mirrors || []) prims.push(mirrorQuad(m));
  assignLamps(prims, cfg, dims, report);
  mapMirrors(prims, report);
  report.materials = {};
  for (const p of prims) {
    const k = `${p.part}/${p.mat}`;
    report.materials[k] = (report.materials[k] || 0) + p.idx.length / 3;
  }

  // --- Geometry.
  const groups = buildGroups(prims.filter((p) => p.idx.length)).map(buildLods);
  const files = new Map();
  const hi = writeGeometry(key, 'hi', groups, report.alias || {});
  const lo = writeGeometry(key, 'lo', groups.map(coarse).filter((g) => g.lods[0].length), report.alias || {});
  const hiName = `${key}.hi.${sha(hi)}.bin`;
  const loName = `${key}.lo.${sha(lo)}.bin`;
  files.set(hiName, hi);
  files.set(loName, lo);
  report.tris = [0, 1, 2].map((k) => groups.reduce((s, g) => s + g.lods[k].length / 3, 0));
  report.verts = groups.reduce((s, g) => s + g.pos.length / 3, 0);
  report.groups = groups.map((g) => ({ part: g.part, set: g.set, blend: g.blend, two: g.two, verts: g.pos.length / 3, tris: g.lods.map((l) => l.length / 3) }));

  // --- Textures.
  const texSets = await packTextures(key, sets, files, cfg);

  await fs.mkdir(OUT, { recursive: true });
  for (const f of await fs.readdir(OUT)) if (f.startsWith(`${key}.`)) await fs.rm(path.join(OUT, f));
  let bytes = 0;
  for (const [name, buf] of files) {
    await fs.writeFile(path.join(OUT, name), buf);
    bytes += buf.length;
  }
  let manifest = {};
  try {
    manifest = JSON.parse(await fs.readFile(MANIFEST, 'utf8'));
  } catch {}
  manifest[key] = { hi: hiName, lo: loName, sets: texSets };
  const sorted = Object.fromEntries(Object.keys(manifest).sort().map((k) => [k, manifest[k]]));
  await fs.writeFile(MANIFEST, `${JSON.stringify(sorted, null, 1)}\n`);
  report.bytes = { hi: hi.length, lo: lo.length, total: bytes };
  await fs.mkdir(REPORTS, { recursive: true });
  await fs.writeFile(path.join(REPORTS, `${key}.json`), `${JSON.stringify(report, null, 1)}\n`);
  console.log(`${key}: ${report.verts} vertices, triangles ${report.tris.join(' / ')}, hi ${(hi.length / 1024).toFixed(0)} KB, lo ${(lo.length / 1024).toFixed(0)} KB, ${files.size} files ${(bytes / 1048576).toFixed(2)} MB`);
  return report;
}

await MeshoptSimplifier.ready;
await MeshoptEncoder.ready;
const args = process.argv.slice(2);
if (!args.length) {
  console.error('usage: node pack.mjs <config.json> [...]');
  process.exit(1);
}
for (const a of args) await packModel(path.resolve(a));
