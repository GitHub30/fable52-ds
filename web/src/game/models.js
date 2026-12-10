// Detailed vehicle models: packed geometry and texture sets, fetched while the game runs.
// The engine's procedural meshes stay in use until a model has arrived, and if it never does.
// Files are written by tools/models/pack.mjs; the format is described there.

import MANIFEST from './models.gen.json';

export const MODEL_VERTEX_LAYOUT = {
  arrayStride: 36,
  attributes: [
    { shaderLocation: 0, offset: 0, format: 'float32x3' },
    { shaderLocation: 1, offset: 12, format: 'snorm16x4' },
    { shaderLocation: 2, offset: 20, format: 'float32x2' },
    { shaderLocation: 3, offset: 28, format: 'unorm8x4' },
    { shaderLocation: 4, offset: 32, format: 'uint8x4' },
  ],
};

const PARTS = ['body', 'glass', 'wheel_f', 'wheel_r', 'wheel_i', 'steer'];
// Longest texture side by quality: for a vehicle seen close up, and for all the others.
export const NEAR_SIDE = [512, 1024, 2048];
export const FAR_SIDE = [256, 512, 512];
// How many vehicles may hold their full geometry at once.
const NEAR_MAX = [1, 3, 5];
const NEAR_RANGE = 30;

/** The texture of a list (largest first) to load for a longest side of `side`. */
const pick = (list, side) => list.find((l) => Math.max(l[0], l[1]) <= side) || list[list.length - 1];

/**
 * The files a model is loaded from: its full or light geometry and its textures at `side`.
 * The page uses this to fetch ahead what the game will ask for first.
 */
export function modelFiles(key, near, side) {
  const e = MANIFEST[key];
  if (!e) return [];
  const out = [near ? e.hi : e.lo];
  for (const s of e.sets) for (const slot of ['a', 'b', 'c']) if (s[slot] && s[slot].length) out.push(pick(s[slot], side)[2]);
  return out;
}

async function unpack(res) {
  const buf = new Uint8Array(await res.arrayBuffer());
  if (buf[0] !== 0x1f || buf[1] !== 0x8b) return buf; // already unpacked on the way
  const stream = new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

/** Packed planes back to one interleaved vertex buffer and an index buffer. */
function decode(raw, com) {
  const hl = new DataView(raw.buffer, raw.byteOffset, raw.byteLength).getUint32(0, true);
  const head = JSON.parse(new TextDecoder().decode(raw.subarray(4, 4 + hl)));
  const { nv, ni } = head;
  let o = 4 + hl;
  const planes16 = (stride) => {
    const out = new Uint16Array(nv * stride);
    for (let c = 0; c < stride; c++) {
      let prev = 0;
      for (let i = 0; i < nv; i++) {
        prev = (prev + (raw[o + i] | (raw[o + nv + i] << 8))) & 0xffff;
        out[i * stride + c] = prev;
      }
      o += nv * 2;
    }
    return out;
  };
  const planes8 = (stride) => {
    const out = new Uint8Array(nv * stride);
    for (let c = 0; c < stride; c++) {
      let prev = 0;
      for (let i = 0; i < nv; i++) {
        prev = (prev + raw[o + i]) & 255;
        out[i * stride + c] = prev;
      }
      o += nv;
    }
    return out;
  };
  const pos = planes16(3);
  const nrm = planes16(2);
  const uv = planes16(2);
  const col = planes8(4);
  const mat = planes8(4);
  const indices = new Uint32Array(ni);
  let prev = 0;
  for (let i = 0; i < ni; i++) {
    const z = (raw[o + i] | (raw[o + ni + i] << 8) | (raw[o + 2 * ni + i] << 16) | (raw[o + 3 * ni + i] << 24)) >>> 0;
    prev = (prev + ((z >>> 1) ^ -(z & 1))) | 0;
    indices[i] = prev;
  }

  const buf = new ArrayBuffer(nv * 36);
  const f32 = new Float32Array(buf);
  const i16 = new Int16Array(buf);
  const u8 = new Uint8Array(buf);
  const parts = PARTS.map(() => []);
  for (const g of head.groups) {
    const [first, count] = g.v;
    const [ox, oy, oz, sx, sy, sz] = g.pq;
    const [u0, v0, su, sv] = g.uq;
    // The engine places a body by its centre of mass; wheels and the steering wheel by their own centre.
    const shift = g.part === 'body' || g.part === 'glass' ? com : [0, 0, 0];
    for (let i = first; i < first + count; i++) {
      f32[i * 9] = ox + pos[i * 3] * sx - shift[0];
      f32[i * 9 + 1] = oy + pos[i * 3 + 1] * sy - shift[1];
      f32[i * 9 + 2] = oz + pos[i * 3 + 2] * sz - shift[2];
      // Octahedral normal.
      let x = (nrm[i * 2] / 65535) * 2 - 1;
      let y = (nrm[i * 2 + 1] / 65535) * 2 - 1;
      const z = 1 - Math.abs(x) - Math.abs(y);
      const t = Math.max(-z, 0);
      x += x >= 0 ? -t : t;
      y += y >= 0 ? -t : t;
      const k = 32767 / (Math.hypot(x, y, z) || 1);
      i16[i * 18 + 6] = x * k;
      i16[i * 18 + 7] = y * k;
      i16[i * 18 + 8] = z * k;
      f32[i * 9 + 5] = u0 + uv[i * 2] * su;
      f32[i * 9 + 6] = v0 + uv[i * 2 + 1] * sv;
    }
    for (let i = first; i < first + count; i++) {
      u8.set(col.subarray(i * 4, i * 4 + 4), i * 36 + 28);
      u8.set(mat.subarray(i * 4, i * 4 + 4), i * 36 + 32);
    }
    const slot = PARTS.indexOf(g.part);
    if (slot >= 0) parts[slot].push({ set: g.set + 1, blend: !!g.blend, two: !!g.two, cut: !!g.cut, base: first, lods: g.l });
  }
  for (const [to, from] of Object.entries(head.alias || {})) {
    const a = PARTS.indexOf(to);
    const b = PARTS.indexOf(from);
    if (a >= 0 && b >= 0 && !parts[a].length) parts[a] = parts[b];
  }
  return { vertices: buf, indices, parts };
}

/** Fills in the smaller levels of a texture by drawing each one from the level above. */
class MipMaker {
  constructor(device) {
    this.device = device;
    this.module = device.createShaderModule({
      code: /* wgsl */ `
struct O { @builtin(position) p: vec4f, @location(0) uv: vec2f };
@vertex fn vs(@builtin(vertex_index) i: u32) -> O {
  let q = vec2f(f32((i << 1u) & 2u), f32(i & 2u));
  return O(vec4f(q * 2.0 - 1.0, 0.0, 1.0), vec2f(q.x, 1.0 - q.y));
}
@group(0) @binding(0) var t: texture_2d<f32>;
@group(0) @binding(1) var s: sampler;
@fragment fn fs(i: O) -> @location(0) vec4f { return textureSample(t, s, i.uv); }`,
    });
    this.sampler = device.createSampler({ magFilter: 'linear', minFilter: 'linear' });
    this.pipes = new Map();
  }

  run(tex) {
    const { device } = this;
    let pipe = this.pipes.get(tex.format);
    if (!pipe) {
      pipe = device.createRenderPipeline({
        layout: 'auto',
        vertex: { module: this.module, entryPoint: 'vs' },
        fragment: { module: this.module, entryPoint: 'fs', targets: [{ format: tex.format }] },
      });
      this.pipes.set(tex.format, pipe);
    }
    const enc = device.createCommandEncoder();
    for (let l = 1; l < tex.mipLevelCount; l++) {
      const pass = enc.beginRenderPass({
        colorAttachments: [{ view: tex.createView({ baseMipLevel: l, mipLevelCount: 1 }), loadOp: 'clear', storeOp: 'store' }],
      });
      pass.setPipeline(pipe);
      pass.setBindGroup(
        0,
        device.createBindGroup({
          layout: pipe.getBindGroupLayout(0),
          entries: [
            { binding: 0, resource: tex.createView({ baseMipLevel: l - 1, mipLevelCount: 1 }) },
            { binding: 1, resource: this.sampler },
          ],
        }),
      );
      pass.draw(3);
      pass.end();
    }
    device.queue.submit([enc.finish()]);
  }
}

export class Models {
  /**
   * @param {GPUDevice} device
   * @param {{ vehicles: { key: string, com: number[] }[] }} meta
   * @param {string} base address of the folder that holds the model files
   * @param {number} quality 0..2
   * @param {GPUBindGroupLayout} layout three textures and a sampler
   */
  constructor(device, meta, base, quality, layout) {
    this.device = device;
    this.base = base;
    this.quality = quality;
    this.layout = layout;
    this.dead = false;
    this.working = false;
    this.order = [];
    // Asked to save data: only the vehicle in use gets a model, and a light one.
    this.frugal = !!(navigator.connection && navigator.connection.saveData);
    this.mips = new MipMaker(device);
    this.sampler = device.createSampler({
      magFilter: 'linear',
      minFilter: 'linear',
      mipmapFilter: 'linear',
      maxAnisotropy: [4, 8, 16][quality] ?? 8,
      addressModeU: 'repeat',
      addressModeV: 'repeat',
    });
    const dot = (rgb, srgb) => {
      const t = device.createTexture({ size: [1, 1], format: srgb ? 'rgba8unorm-srgb' : 'rgba8unorm', usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST });
      device.queue.writeTexture({ texture: t }, new Uint8Array([...rgb, 255]), {}, [1, 1]);
      return t;
    };
    // Stand-ins: white, a flat normal with full roughness, no occlusion with full metal and no glow.
    this.plain = [dot([255, 255, 255], true), dot([128, 128, 255], false), dot([255, 255, 0], false)];
    this.plainGroup = this.group(this.plain);
    this.list = meta.vehicles.map((v) => {
      const entry = base ? MANIFEST[v.key] : null;
      return entry ? { key: v.key, entry, com: v.com || [0, 0, 0], far: null, near: null, sets: null, side: 0, ready: null, wantNear: false, seen: 0, retry: 0 } : null;
    });
    // Street trees follow the vehicles. They are everywhere, so each one is loaded whole, once.
    this.vehicles = this.list.length;
    for (const key of meta.mesh?.treeKinds || []) {
      const entry = base ? MANIFEST[key] : null;
      this.list.push(entry ? { key, entry, com: [0, 0, 0], tree: true, far: null, near: null, sets: null, side: 0, ready: null, wantNear: true, seen: 0, retry: 0 } : null);
    }
  }

  group(tex) {
    return this.device.createBindGroup({
      layout: this.layout,
      entries: [
        { binding: 0, resource: tex[0].createView() },
        { binding: 1, resource: tex[1].createView() },
        { binding: 2, resource: tex[2].createView() },
        { binding: 3, resource: this.sampler },
      ],
    });
  }

  /** What to draw for a vehicle, or null while only its procedural mesh is there. */
  get(i) {
    const m = this.list[i];
    return m ? m.ready : null;
  }

  /** What to draw for street tree kind k, or null while the procedural one stands in. */
  tree(k) {
    const m = this.list[this.vehicles + k];
    return m ? m.ready : null;
  }

  /**
   * Tell the loader which vehicles matter now.
   * @param {number} active index of the vehicle in use, or -1 on foot (the one left behind
   *   then gives its place to the vehicle walked up to)
   * @param {Float32Array} dist distance from the camera per vehicle
   */
  plan(active, dist) {
    if (this.dead) return;
    const now = performance.now();
    const ids = this.list.map((m, i) => i).filter((i) => this.list[i] && !this.list[i].tree);
    ids.sort((a, b) => (a === active ? -1 : b === active ? 1 : dist[a] - dist[b]));
    let room = NEAR_MAX[this.quality] ?? 3;
    for (const i of ids) {
      const m = this.list[i];
      const near = !this.frugal && room > 0 && (i === active || dist[i] < NEAR_RANGE);
      if (near) {
        room--;
        m.seen = now;
      }
      m.wantNear = near;
    }
    const trees = this.frugal ? [] : this.list.map((m, i) => i).filter((i) => this.list[i]?.tree);
    // The vehicle in use and those close to the camera come before the street trees, so the
    // one being walked up to sharpens first; the rest follow the trees.
    const close = ids.filter((i) => this.list[i].wantNear);
    const rest = ids.filter((i) => !this.list[i].wantNear);
    this.order = this.frugal ? ids.filter((i) => i === active) : [...close, ...trees, ...rest];
    this.pump();
  }

  next() {
    const now = performance.now();
    for (const i of this.order) {
      const m = this.list[i];
      if (m.retry > now) continue;
      if (m.tree) {
        if (!m.near) return () => this.load(m, true);
        continue;
      }
      // A vehicle close by goes straight to full detail instead of first fetching the light one.
      if (m.wantNear && !m.near) return () => this.load(m, true);
      if (!m.far && !m.near) return () => this.load(m, false);
      // Full geometry nobody has looked at for a while makes room for the next vehicle,
      // once the light one is there to take its place.
      if (!m.wantNear && m.near && now - m.seen > 5000) return m.far ? () => this.release(m) : () => this.load(m, false);
    }
    return null;
  }

  async pump() {
    if (this.working || this.dead) return;
    this.working = true;
    try {
      for (;;) {
        const job = this.next();
        if (!job) break;
        await job();
        if (this.dead) break;
      }
    } finally {
      this.working = false;
    }
  }

  async fetch(name) {
    const res = await fetch(new URL(name, this.base));
    if (!res.ok) throw new Error(`model file ${res.status}`);
    return res;
  }

  async geometry(m, near) {
    const raw = await unpack(await this.fetch(near ? m.entry.hi : m.entry.lo));
    if (this.dead) return null;
    const g = decode(raw, m.com);
    const { device } = this;
    const vbuf = device.createBuffer({ size: g.vertices.byteLength, usage: GPUBufferUsage.VERTEX, mappedAtCreation: true });
    new Uint8Array(vbuf.getMappedRange()).set(new Uint8Array(g.vertices));
    vbuf.unmap();
    const ibuf = device.createBuffer({ size: Math.max(4, g.indices.byteLength), usage: GPUBufferUsage.INDEX, mappedAtCreation: true });
    new Uint32Array(ibuf.getMappedRange()).set(g.indices);
    ibuf.unmap();
    return { vbuf, ibuf, parts: g.parts };
  }

  async texture(list, side, srgb) {
    const [w, h, name] = pick(list, side);
    const blob = await (await this.fetch(name)).blob();
    const bmp = await createImageBitmap(blob, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
    if (this.dead) {
      bmp.close();
      return null;
    }
    const tex = this.device.createTexture({
      size: [w, h],
      format: srgb ? 'rgba8unorm-srgb' : 'rgba8unorm',
      mipLevelCount: Math.floor(Math.log2(Math.max(w, h))) + 1,
      usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST | GPUTextureUsage.RENDER_ATTACHMENT,
    });
    this.device.queue.copyExternalImageToTexture({ source: bmp }, { texture: tex }, [w, h]);
    bmp.close();
    this.mips.run(tex);
    return tex;
  }

  /** Bind groups for every texture set of a model; index 0 serves untextured parts. */
  async textures(m, side) {
    const own = [];
    try {
      const sets = await Promise.all(
        m.entry.sets.map(async (s) => {
          const tex = await Promise.all(
            ['a', 'b', 'c'].map(async (slot, k) => {
              if (!s[slot] || !s[slot].length) return this.plain[k];
              const t = await this.texture(s[slot], side, k === 0);
              if (t) own.push(t);
              return t;
            }),
          );
          return tex.every(Boolean) ? this.group(tex) : null;
        }),
      );
      if (this.dead || sets.some((s) => !s)) throw new Error('stopped');
      return { groups: [this.plainGroup, ...sets], own, side };
    } catch (e) {
      for (const t of own) t.destroy();
      throw e;
    }
  }

  async load(m, near) {
    try {
      const side = (near ? NEAR_SIDE : FAR_SIDE)[this.quality] ?? 512;
      const [geo, tex] = await Promise.all([this.geometry(m, near), !m.sets || m.sets.side < side ? this.textures(m, side) : null]);
      if (this.dead || !geo) {
        geo?.vbuf.destroy();
        geo?.ibuf.destroy();
        for (const t of tex?.own || []) t.destroy();
        return;
      }
      if (near) m.near = geo;
      else m.far = geo;
      if (tex) this.swap(m, tex);
      this.show(m);
    } catch {
      // Offline or a file that is gone: the procedural mesh stays, and there is another try later.
      m.retry = performance.now() + 30000;
    }
  }

  async release(m) {
    try {
      const side = FAR_SIDE[this.quality] ?? 512;
      const tex = m.sets && m.sets.side > side ? await this.textures(m, side) : null;
      if (this.dead) return;
      const old = m.near;
      m.near = null;
      if (tex) this.swap(m, tex);
      this.show(m);
      old?.vbuf.destroy();
      old?.ibuf.destroy();
    } catch {
      m.retry = performance.now() + 30000;
    }
  }

  swap(m, tex) {
    const old = m.sets;
    m.sets = tex;
    for (const t of old?.own || []) t.destroy();
  }

  show(m) {
    const geo = m.near || m.far;
    m.ready = geo && m.sets ? { vbuf: geo.vbuf, ibuf: geo.ibuf, parts: geo.parts, sets: m.sets.groups, full: !!m.near } : null;
  }

  destroy() {
    this.dead = true;
    for (const m of this.list) {
      if (!m) continue;
      m.ready = null;
      for (const g of [m.near, m.far]) {
        g?.vbuf.destroy();
        g?.ibuf.destroy();
      }
      for (const t of m.sets?.own || []) t.destroy();
    }
    for (const t of this.plain) t.destroy();
  }
}
