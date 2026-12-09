// Minimal reader for glTF 2.0 binary files: scene graph, accessors, materials and images.
// Only what the packer needs; no animation, skins, sparse accessors or Draco.

const COMPS = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
const TYPES = {
  5120: [Int8Array, 1],
  5121: [Uint8Array, 1],
  5122: [Int16Array, 2],
  5123: [Uint16Array, 2],
  5125: [Uint32Array, 4],
  5126: [Float32Array, 4],
};
const NORMALISE = { 5120: 127, 5121: 255, 5122: 32767, 5123: 65535 };

export function readGlb(bytes) {
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (dv.getUint32(0, true) !== 0x46546c67) throw new Error('not a GLB file');
  if (dv.getUint32(4, true) !== 2) throw new Error('unsupported glTF version');
  let off = 12;
  let json = null;
  let bin = null;
  while (off < bytes.byteLength) {
    const len = dv.getUint32(off, true);
    const type = dv.getUint32(off + 4, true);
    const chunk = bytes.subarray(off + 8, off + 8 + len);
    if (type === 0x4e4f534a) json = JSON.parse(new TextDecoder().decode(chunk));
    else if (type === 0x004e4942) bin = chunk;
    off += 8 + len + ((4 - (len % 4)) % 4);
  }
  if (!json) throw new Error('GLB without a JSON chunk');
  return new Glb(json, bin);
}

// --- 4x4 matrices, column major.
export const IDENT = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];

export function mul(a, b) {
  const o = new Array(16);
  for (let c = 0; c < 4; c++) {
    for (let r = 0; r < 4; r++) {
      let s = 0;
      for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k];
      o[c * 4 + r] = s;
    }
  }
  return o;
}

export function fromTRS(t = [0, 0, 0], q = [0, 0, 0, 1], s = [1, 1, 1]) {
  const [x, y, z, w] = q;
  const [sx, sy, sz] = s;
  return [
    (1 - 2 * (y * y + z * z)) * sx, 2 * (x * y + z * w) * sx, 2 * (x * z - y * w) * sx, 0,
    2 * (x * y - z * w) * sy, (1 - 2 * (x * x + z * z)) * sy, 2 * (y * z + x * w) * sy, 0,
    2 * (x * z + y * w) * sz, 2 * (y * z - x * w) * sz, (1 - 2 * (x * x + y * y)) * sz, 0,
    t[0], t[1], t[2], 1,
  ];
}

export function point(m, p) {
  return [
    m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12],
    m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13],
    m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14],
  ];
}

/** Upper 3x3 of the inverse transpose, for normals. */
export function normalMatrix(m) {
  const [a, b, c, , d, e, f, , g, h, i] = m;
  const A = e * i - f * h;
  const B = f * g - d * i;
  const C = d * h - e * g;
  const det = a * A + b * B + c * C || 1;
  // Cofactor matrix divided by the determinant (= inverse transpose), column major.
  return [A / det, B / det, C / det, (c * h - b * i) / det, (a * i - c * g) / det, (b * g - a * h) / det, (b * f - c * e) / det, (c * d - a * f) / det, (a * e - b * d) / det];
}

export function dir3(n, v) {
  return [n[0] * v[0] + n[3] * v[1] + n[6] * v[2], n[1] * v[0] + n[4] * v[1] + n[7] * v[2], n[2] * v[0] + n[5] * v[1] + n[8] * v[2]];
}

class Glb {
  constructor(json, bin) {
    this.json = json;
    this.bin = bin;
    const nodes = json.nodes || [];
    this.world = new Array(nodes.length).fill(null);
    this.parent = new Array(nodes.length).fill(-1);
    nodes.forEach((n, i) => (n.children || []).forEach((c) => (this.parent[c] = i)));
    const local = (n) => n.matrix || fromTRS(n.translation, n.rotation, n.scale);
    const visit = (i, m) => {
      const w = mul(m, local(nodes[i]));
      this.world[i] = w;
      (nodes[i].children || []).forEach((c) => visit(c, w));
    };
    const scene = json.scenes?.[json.scene ?? 0];
    const roots = scene ? scene.nodes : nodes.map((_, i) => i).filter((i) => this.parent[i] < 0);
    roots.forEach((r) => visit(r, IDENT));
  }

  /** Accessor as a flat Float32Array (attributes) or Uint32Array (indices). */
  accessor(index, asIndex = false) {
    const a = this.json.accessors[index];
    if (a.sparse) throw new Error('sparse accessors are not supported');
    const n = COMPS[a.type];
    const [Ctor, size] = TYPES[a.componentType];
    const out = asIndex ? new Uint32Array(a.count * n) : new Float32Array(a.count * n);
    if (a.bufferView === undefined) return out;
    const view = this.json.bufferViews[a.bufferView];
    const stride = view.byteStride || n * size;
    const base = this.bin.byteOffset + (view.byteOffset || 0) + (a.byteOffset || 0);
    const dv = new DataView(this.bin.buffer, base, (a.count - 1) * stride + n * size);
    const get = {
      5120: (o) => dv.getInt8(o),
      5121: (o) => dv.getUint8(o),
      5122: (o) => dv.getInt16(o, true),
      5123: (o) => dv.getUint16(o, true),
      5125: (o) => dv.getUint32(o, true),
      5126: (o) => dv.getFloat32(o, true),
    }[a.componentType];
    const k = a.normalized && !asIndex ? 1 / NORMALISE[a.componentType] : 1;
    for (let i = 0; i < a.count; i++) {
      for (let c = 0; c < n; c++) out[i * n + c] = get(i * stride + c * size) * k;
    }
    void Ctor;
    return out;
  }

  image(index) {
    const img = this.json.images[index];
    if (img.bufferView === undefined) throw new Error('external images are not supported');
    const view = this.json.bufferViews[img.bufferView];
    return this.bin.subarray(view.byteOffset || 0, (view.byteOffset || 0) + view.byteLength);
  }

  /** Image index behind a texture reference, or -1. */
  textureImage(ref) {
    if (!ref) return -1;
    const t = this.json.textures[ref.index];
    return t?.source ?? -1;
  }
}
