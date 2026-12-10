// Forward renderer on raw WebGPU: shadow map, mirror views, MSAA main view.
// The engine supplies camera uniforms, an instance array and a draw list every frame.

import { SCENE_WGSL, SHADOW_WGSL, SKY_WGSL } from './shaders.js';
import { paintAtlas, uploadWithMips } from './atlas.js';
import { HUD } from './engine.js';
import { MODEL_SHADOW_WGSL, MODEL_WGSL } from './model_shaders.js';
import { MODEL_VERTEX_LAYOUT, Models } from './models.js';
import { Grass, LAYERS as GRASS_LAYERS } from './grass.js';

const SHADOW_SIZE = 2048;
const MIRROR_W = 1024;
const MIRROR_H = 512;
const SLOT_STRIDE = 512;
const PASS_MAIN = 1;
const PASS_MIRROR = 2;
const PASS_SHADOW = 4;
const TWO_SIDED = 8;
const BLEND = 16;
const GUIDE = 32;
const COCKPIT = 64;
// Camera distance (for a car-sized vehicle) up to which each level of detail is used, by quality.
const LOD_RANGE = [
  [7, 24],
  [14, 42],
  [22, 60],
];
// Street trees: camera distance up to which the full tree and then the light one are drawn.
const TREE_RANGE = [
  [14, 70],
  [24, 100],
  [40, 140],
];

const VERTEX_LAYOUT = {
  arrayStride: 32,
  attributes: [
    { shaderLocation: 0, offset: 0, format: 'float32x3' },
    { shaderLocation: 1, offset: 12, format: 'float32x3' },
    { shaderLocation: 2, offset: 24, format: 'unorm8x4' },
    { shaderLocation: 3, offset: 28, format: 'uint8x4' },
  ],
};

export function webgpuSupported() {
  return typeof navigator !== 'undefined' && 'gpu' in navigator;
}

export class Renderer {
  /**
   * @param {HTMLCanvasElement} canvas
   * @param {Awaited<ReturnType<import('./engine.js').loadEngine>>} engine
   * @param {{ quality?: number, modelsUrl?: string, onLost?: (info: GPUDeviceLostInfo) => void }} [opts]
   */
  static async create(canvas, engine, opts = {}) {
    if (!webgpuSupported()) throw new Error('webgpu-unsupported');
    const adapter =
      (await navigator.gpu.requestAdapter({ powerPreference: 'high-performance' })) ||
      (await navigator.gpu.requestAdapter());
    if (!adapter) throw new Error('webgpu-no-adapter');
    const device = await adapter.requestDevice();
    const r = new Renderer(canvas, engine, device, opts);
    await r.init();
    return r;
  }

  constructor(canvas, engine, device, opts) {
    this.canvas = canvas;
    this.engine = engine;
    this.device = device;
    this.quality = opts.quality ?? 1;
    this.modelsUrl = opts.modelsUrl || '';
    this.scale = 1;
    this.lost = false;
    this.frameMs = 16;
    this.quick = 16;
    this.pace = 0;
    this.from = null;
    this.raised = false;
    this.calm = 0;
    this.retry = 4000;
    this.closing = false;
    device.addEventListener?.('uncapturederror', (e) => console.warn('GPU error:', e.error?.message));
    device.lost.then((info) => {
      this.lost = true;
      console.warn('GPU device lost:', info.reason, info.message);
      // "destroyed" is also what a browser reports when it takes the device away itself.
      if (!this.closing) opts.onLost?.(info);
    });
  }

  async init() {
    const { device, canvas, engine } = this;
    const ctx = canvas.getContext('webgpu');
    this.ctx = ctx;
    // Colour is sRGB-encoded in the fragment shader, so the canvas keeps its plain format.
    this.viewFormat = navigator.gpu.getPreferredCanvasFormat();
    ctx.configure({ device, format: this.viewFormat, alphaMode: 'opaque' });
    this.samples = this.quality === 0 ? 1 : 4;

    // --- Static geometry.
    const verts = engine.verts();
    const indices = engine.indices();
    this.vbuf = device.createBuffer({ size: (verts.byteLength + 3) & ~3, usage: GPUBufferUsage.VERTEX | GPUBufferUsage.COPY_DST });
    device.queue.writeBuffer(this.vbuf, 0, verts);
    this.ibuf = device.createBuffer({ size: indices.byteLength, usage: GPUBufferUsage.INDEX | GPUBufferUsage.COPY_DST });
    device.queue.writeBuffer(this.ibuf, 0, indices);
    this.meshes = engine.meshTable().slice();

    // --- Per-frame buffers.
    const gsize = engine.meta.sizes.globals * 4;
    this.gsize = gsize;
    this.ubuf = device.createBuffer({ size: SLOT_STRIDE * 5, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST });
    this.instCap = 512;
    this.instBytes = engine.meta.sizes.inst * 4;
    this.instBuf = device.createBuffer({ size: this.instCap * this.instBytes, usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_DST });

    // --- Textures.
    this.shadowTex = device.createTexture({
      size: [SHADOW_SIZE, SHADOW_SIZE],
      format: 'depth32float',
      usage: GPUTextureUsage.RENDER_ATTACHMENT | GPUTextureUsage.TEXTURE_BINDING,
    });
    this.mirrorTex = device.createTexture({
      size: [MIRROR_W, MIRROR_H],
      format: 'rgba8unorm-srgb',
      usage: GPUTextureUsage.RENDER_ATTACHMENT | GPUTextureUsage.TEXTURE_BINDING,
    });
    this.mirrorDepth = device.createTexture({ size: [MIRROR_W, MIRROR_H], format: 'depth32float', usage: GPUTextureUsage.RENDER_ATTACHMENT });
    // Views are made once: a new view per frame also means a new framebuffer per frame.
    this.shadowView = this.shadowTex.createView();
    this.mirrorView = this.mirrorTex.createView();
    this.mirrorDepthView = this.mirrorDepth.createView();
    this.dummyTex = device.createTexture({ size: [1, 1], format: 'rgba8unorm-srgb', usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST });
    device.queue.writeTexture({ texture: this.dummyTex }, new Uint8Array([20, 22, 26, 255]), {}, [1, 1]);
    this.atlasTex = uploadWithMips(device, paintAtlas(engine.meta));
    const linear = device.createSampler({
      magFilter: 'linear',
      minFilter: 'linear',
      mipmapFilter: 'linear',
      maxAnisotropy: 8,
      addressModeU: 'clamp-to-edge',
      addressModeV: 'clamp-to-edge',
    });
    const cmp = device.createSampler({ compare: 'less', magFilter: 'linear', minFilter: 'linear' });

    // --- Layouts and bind groups.
    const VF = GPUShaderStage.VERTEX | GPUShaderStage.FRAGMENT;
    const l0Scene = device.createBindGroupLayout({
      entries: [
        { binding: 0, visibility: VF, buffer: { type: 'uniform', minBindingSize: gsize } },
        { binding: 1, visibility: GPUShaderStage.FRAGMENT, texture: { sampleType: 'depth' } },
        { binding: 2, visibility: GPUShaderStage.FRAGMENT, sampler: { type: 'comparison' } },
        { binding: 3, visibility: GPUShaderStage.FRAGMENT, texture: { sampleType: 'float' } },
        { binding: 4, visibility: GPUShaderStage.FRAGMENT, sampler: { type: 'filtering' } },
        { binding: 5, visibility: GPUShaderStage.FRAGMENT, texture: { sampleType: 'float' } },
      ],
    });
    const l0Shadow = device.createBindGroupLayout({
      entries: [{ binding: 0, visibility: GPUShaderStage.VERTEX, buffer: { type: 'uniform', minBindingSize: gsize } }],
    });
    const l1 = device.createBindGroupLayout({
      entries: [{ binding: 0, visibility: VF, buffer: { type: 'read-only-storage' } }],
    });
    this.l1 = l1;
    const tex = { visibility: GPUShaderStage.FRAGMENT, texture: { sampleType: 'float' } };
    const l2 = device.createBindGroupLayout({
      entries: [
        { binding: 0, ...tex },
        { binding: 1, ...tex },
        { binding: 2, ...tex },
        { binding: 3, visibility: GPUShaderStage.FRAGMENT, sampler: { type: 'filtering' } },
      ],
    });
    const sceneBG = (slot, mirror) =>
      device.createBindGroup({
        layout: l0Scene,
        entries: [
          { binding: 0, resource: { buffer: this.ubuf, offset: slot * SLOT_STRIDE, size: gsize } },
          { binding: 1, resource: this.shadowTex.createView() },
          { binding: 2, resource: cmp },
          { binding: 3, resource: this.atlasTex.createView() },
          { binding: 4, resource: linear },
          { binding: 5, resource: mirror.createView() },
        ],
      });
    this.bgMain = sceneBG(0, this.mirrorTex);
    this.bgMirror = [1, 2, 3].map((s) => sceneBG(s, this.dummyTex));
    this.bgShadow = device.createBindGroup({
      layout: l0Shadow,
      entries: [{ binding: 0, resource: { buffer: this.ubuf, offset: 4 * SLOT_STRIDE, size: gsize } }],
    });
    this.makeInstBG();

    // --- Pipelines.
    const scene = device.createShaderModule({ code: SCENE_WGSL });
    const sky = device.createShaderModule({ code: SKY_WGSL });
    const shadow = device.createShaderModule({ code: SHADOW_WGSL });
    const layoutScene = device.createPipelineLayout({ bindGroupLayouts: [l0Scene, l1] });
    const layoutShadow = device.createPipelineLayout({ bindGroupLayouts: [l0Shadow, l1] });
    const model = device.createShaderModule({ code: MODEL_WGSL });
    const modelShadow = device.createShaderModule({ code: MODEL_SHADOW_WGSL });
    const layoutModel = device.createPipelineLayout({ bindGroupLayouts: [l0Scene, l1, l2] });
    const alpha = {
      color: { srcFactor: 'src-alpha', dstFactor: 'one-minus-src-alpha' },
      alpha: { srcFactor: 'one', dstFactor: 'one-minus-src-alpha' },
    };
    const grassR = (GRASS_LAYERS[this.quality] ?? GRASS_LAYERS[1])[2];
    const scenePipe = (format, samples, cull, blend, depthWrite) =>
      device.createRenderPipelineAsync({
        layout: layoutScene,
        vertex: { module: scene, entryPoint: 'vs', buffers: [VERTEX_LAYOUT] },
        fragment: {
          module: scene,
          entryPoint: 'fs',
          targets: [{ format, blend: blend ? alpha : undefined }],
          constants: format === this.viewFormat ? { GRASS_R: grassR } : {},
        },
        primitive: { topology: 'triangle-list', cullMode: cull, frontFace: 'ccw' },
        depthStencil: { format: 'depth32float', depthWriteEnabled: depthWrite, depthCompare: 'greater' },
        multisample: { count: samples },
      });
    const modelPipe = (format, samples, cull, blend, cut) =>
      device.createRenderPipelineAsync({
        layout: layoutModel,
        vertex: { module: model, entryPoint: 'vs', buffers: [MODEL_VERTEX_LAYOUT] },
        fragment: {
          module: model,
          entryPoint: 'fs',
          targets: [{ format, blend: blend ? alpha : undefined }],
          constants: cut && samples > 1 ? { A2C: 1 } : {},
        },
        primitive: { topology: 'triangle-list', cullMode: cull, frontFace: 'ccw' },
        depthStencil: { format: 'depth32float', depthWriteEnabled: !blend, depthCompare: 'greater' },
        multisample: { count: samples, alphaToCoverageEnabled: !!cut && samples > 1 },
      });
    const skyPipe = (format, samples) =>
      device.createRenderPipelineAsync({
        layout: layoutScene,
        vertex: { module: sky, entryPoint: 'vs' },
        fragment: { module: sky, entryPoint: 'fs', targets: [{ format }] },
        primitive: { topology: 'triangle-list' },
        depthStencil: { format: 'depth32float', depthWriteEnabled: false, depthCompare: 'always' },
        multisample: { count: samples },
      });
    const set = async (format, samples) => {
      const [opaque, two, blend, guide, skyP] = await Promise.all([
        scenePipe(format, samples, 'back', false, true),
        scenePipe(format, samples, 'none', false, true),
        scenePipe(format, samples, 'none', true, false),
        scenePipe(format, samples, 'none', true, false),
        skyPipe(format, samples),
      ]);
      return { opaque, two, blend, guide, sky: skyP, model: { opaque: null, two: null, blend: null } };
    };
    const modelSet = async (format, samples) => {
      const [opaque, two, blend, cut] = await Promise.all([
        modelPipe(format, samples, 'back', false),
        modelPipe(format, samples, 'none', false),
        modelPipe(format, samples, 'none', true),
        modelPipe(format, samples, 'none', false, true),
      ]);
      return { opaque, two, blend, cut };
    };
    const shadowState = {
      primitive: { topology: 'triangle-list', cullMode: 'none' },
      depthStencil: { format: 'depth32float', depthWriteEnabled: true, depthCompare: 'less', depthBias: 2, depthBiasSlopeScale: 2.5 },
    };
    const [main, mirror, shadowPipe] = await Promise.all([
      set(this.viewFormat, this.samples),
      set('rgba8unorm-srgb', 1),
      device.createRenderPipelineAsync({
        layout: layoutShadow,
        vertex: { module: shadow, entryPoint: 'vs', buffers: [VERTEX_LAYOUT] },
        ...shadowState,
      }),
    ]);
    this.pipes = {
      main,
      mirror,
      shadow: { opaque: shadowPipe, two: shadowPipe, model: { opaque: null, two: null, blend: null } },
    };
    // The detailed vehicles' shader is large and phone GPU drivers can take a long time over
    // it: the game starts with the engine's own vehicle meshes and the models take their place
    // once their pipelines exist. If they cannot be built, the simple meshes stay.
    this.modelsReady = false;
    Promise.all([
      modelSet(this.viewFormat, this.samples),
      modelSet('rgba8unorm-srgb', 1),
      device.createRenderPipelineAsync({
        layout: layoutShadow,
        vertex: { module: modelShadow, entryPoint: 'vs', buffers: [MODEL_VERTEX_LAYOUT] },
        ...shadowState,
      }),
      device.createRenderPipelineAsync({
        layout: device.createPipelineLayout({ bindGroupLayouts: [l0Shadow, l1, l2] }),
        vertex: { module: modelShadow, entryPoint: 'vs_cut', buffers: [MODEL_VERTEX_LAYOUT] },
        fragment: { module: modelShadow, entryPoint: 'fs_cut', targets: [] },
        ...shadowState,
      }),
    ])
      .then(([mMain, mMirror, mShadow, mCut]) => {
        if (this.lost) return;
        this.pipes.main.model = mMain;
        this.pipes.mirror.model = mMirror;
        this.pipes.shadow.model = { opaque: mShadow, two: mShadow, blend: null, cut: mCut };
        this.modelsReady = true;
      })
      .catch(() => {});
    const mesh = engine.meta.mesh || { vehicles: 0, slots: 1 };
    this.vehBase = mesh.vehicles;
    this.vehSlots = mesh.slots;
    this.vehCount = engine.meta.vehicles.length;
    this.vehDist = new Float32Array(this.vehCount).fill(1e9);
    this.vehOwn = new Uint8Array(this.vehCount);
    this.vehScale = engine.meta.vehicles.map((v) => Math.max(1, (v.len || 4.6) / 4.6));
    this.treeBase = mesh.trees ?? -1;
    this.treeKinds = (mesh.treeKinds || []).length;
    // Per tree kind: instances regrouped by distance, as [first, count] for each level of detail.
    this.treeLod = new Map();
    this.scratch = new Float32Array(0);
    this.models = new Models(device, engine.meta, this.modelsUrl, this.quality, l2);
    // Grass comes in once its map and pipelines are ready; the flat lawn is there until then.
    this.grass = new Grass(device, { format: this.viewFormat, samples: this.samples, quality: this.quality, l0: l0Scene, l1 });
    this.grass.init(this.vbuf, this.ibuf, [this.meshes[0], this.meshes[1], this.meshes[2]], VERTEX_LAYOUT).catch((e) => console.warn('grass:', e?.message));
    this.frames = 0;
    this.resize();
  }

  makeInstBG() {
    this.bgInst = this.device.createBindGroup({ layout: this.l1, entries: [{ binding: 0, resource: { buffer: this.instBuf } }] });
  }

  /** Match the drawing buffer to the element size, device pixel ratio and quality. */
  resize() {
    const { canvas, device } = this;
    const cap = [1, 1.5, 2][this.quality] ?? 1.5;
    const dpr = Math.min(window.devicePixelRatio || 1, cap) * this.scale;
    const max = device.limits.maxTextureDimension2D;
    const w = Math.max(16, Math.min(max, Math.round(canvas.clientWidth * dpr)));
    const h = Math.max(16, Math.min(max, Math.round(canvas.clientHeight * dpr)));
    if (w === this.w && h === this.h) return;
    this.w = w;
    this.h = h;
    canvas.width = w;
    canvas.height = h;
    this.depthTex?.destroy();
    this.msaaTex?.destroy();
    this.depthTex = device.createTexture({ size: [w, h], format: 'depth32float', sampleCount: this.samples, usage: GPUTextureUsage.RENDER_ATTACHMENT });
    this.depthView = this.depthTex.createView();
    if (this.samples > 1) {
      this.msaaTex = device.createTexture({ size: [w, h], format: this.viewFormat, sampleCount: this.samples, usage: GPUTextureUsage.RENDER_ATTACHMENT });
      this.msaaView = this.msaaTex.createView();
    }
  }

  get aspect() {
    return this.w / Math.max(1, this.h);
  }

  /**
   * Dynamic resolution. Frames are measured by the display's frame interval, so "fast"
   * can only mean "holding the refresh rate": after a calm period one step is tried again,
   * and the wait doubles every time that step has to be taken back.
   *
   * A slow pace is not always the picture's size: a 30 Hz display, a power-saving frame cap
   * or a busy CPU look the same from here. So a descent that reaches the floor without
   * buying anything is undone, and that pace is accepted as normal from then on.
   */
  adapt(ms) {
    this.quick += (ms - this.quick) * 0.2;
    this.frameMs += (ms - this.frameMs) * 0.05;
    this.calm += ms;
    if (this.frameMs < this.pace) this.pace = this.frameMs;
    const slow = Math.max(24, this.pace * 1.35);
    const fast = Math.max(19, this.pace * 1.12);
    const set = (scale) => {
      this.scale = scale;
      this.frameMs = Math.max(17, this.pace);
      this.calm = 0;
      this.resize();
    };
    if (this.frameMs > slow && this.scale > 0.55) {
      this.from ??= { scale: this.scale, ms: this.quick };
      if (this.raised) this.retry = Math.min(60000, this.retry * 2);
      this.raised = false;
      set(Math.max(0.55, this.scale - 0.1));
    } else if (this.from && this.calm > 2000) {
      const { scale, ms: before } = this.from;
      this.from = null;
      if (this.quick > before * 0.88) {
        this.pace = this.quick;
        set(scale);
      }
    } else if (!this.from && this.frameMs < fast && this.scale < 1 && this.calm > this.retry) {
      this.raised = true;
      set(Math.min(1, this.scale + 0.05));
    }
  }

  /** Camera distance and seat state per vehicle, and what the model loader should fetch. */
  survey(draws, inst, globals, hud) {
    const n = this.engine.meta.sizes.inst;
    this.vehDist.fill(1e9);
    this.vehOwn.fill(0);
    for (let i = 0; i < draws.length; i += 4) {
      const rel = draws[i] - this.vehBase;
      if (rel < 0 || rel % this.vehSlots !== 0) continue;
      const vi = rel / this.vehSlots;
      if (vi >= this.vehCount) continue;
      const k = draws[i + 1] * n;
      // Camera position follows three matrices in the uniforms of the main view.
      this.vehDist[vi] = Math.hypot(inst[k + 12] - globals[48], inst[k + 13] - globals[49], inst[k + 14] - globals[50]);
      this.vehOwn[vi] = draws[i + 3] & COCKPIT ? 1 : 0;
    }
    if (this.frames++ % 20 === 0 && this.modelsReady) this.models.plan(hud[HUD.ON_FOOT] ? -1 : Math.round(hud[HUD.VEHICLE]), this.vehDist);
  }

  /** Level of detail for a vehicle in a view: 0 main, 1 mirror, 2 shadow. */
  lod(vi, view) {
    if (this.vehOwn[vi]) return view === 0 ? 0 : 1;
    const d = this.vehDist[vi] / this.vehScale[vi];
    const [a, b] = LOD_RANGE[this.quality] ?? LOD_RANGE[1];
    const l = d < a ? 0 : d < b ? 1 : 2;
    return view === 0 ? l : Math.max(1, l + (view === 1 ? 1 : 0));
  }

  /**
   * @param {GPURenderPassEncoder} pass
   * @param {Uint32Array} draws mesh, first instance, count, flags
   * @param {number} mask pass bit
   * @param {object} pipes pipelines of this view
   * @param {boolean} blendPhase transparent surfaces follow all opaque ones
   * @param {number} view 0 main, 1 mirror, 2 shadow
   */
  drawList(pass, draws, mask, pipes, blendPhase, view) {
    const m = this.meshes;
    let current = null;
    let own = true; // the engine's buffers are bound
    for (let i = 0; i < draws.length; i += 4) {
      const flags = draws[i + 3];
      if (!(flags & mask)) continue;
      const tk = draws[i] - this.treeBase;
      const tree = this.modelsReady && tk >= 0 && tk < this.treeKinds ? this.models.tree(tk) : null;
      if (tree && this.treeLod.has(draws[i])) {
        if (blendPhase) continue;
        const buckets = this.treeLod.get(draws[i]);
        for (let b = 0; b < 3; b++) {
          const [firstInst, n] = buckets[b];
          if (!n) continue;
          // Mirrors and the shadow map never need the full tree.
          const lod = view === 0 ? b : Math.max(b, 1);
          for (const g of tree.parts[0]) {
            const [first, count] = g.lods[Math.min(lod, g.lods.length - 1)];
            if (!count) continue;
            const p = g.cut ? pipes.model.cut : g.two ? pipes.model.two : pipes.model.opaque;
            if (!p) continue;
            if (own || current !== tree) {
              pass.setVertexBuffer(0, tree.vbuf);
              pass.setIndexBuffer(tree.ibuf, 'uint32');
              own = false;
              current = tree;
            }
            pass.setPipeline(p);
            if (view !== 2 || g.cut) pass.setBindGroup(2, tree.sets[g.set] || tree.sets[0]);
            pass.drawIndexed(count, n, first, g.base, firstInst);
          }
        }
        continue;
      }
      const rel = draws[i] - this.vehBase;
      const vi = rel >= 0 ? Math.floor(rel / this.vehSlots) : -1;
      const model = this.modelsReady && vi >= 0 && vi < this.vehCount ? this.models.get(vi) : null;
      if (model) {
        // A detailed model takes the place of the procedural part; it sorts its own surfaces
        // into opaque and transparent ones.
        const lod = this.lod(vi, view);
        for (const g of model.parts[rel % this.vehSlots]) {
          if (g.blend !== blendPhase) continue;
          const p = g.blend ? pipes.model.blend : g.two ? pipes.model.two : pipes.model.opaque;
          if (!p) continue;
          if (own || current !== model) {
            pass.setVertexBuffer(0, model.vbuf);
            pass.setIndexBuffer(model.ibuf, 'uint32');
            own = false;
            current = model;
          }
          pass.setPipeline(p);
          if (view !== 2) pass.setBindGroup(2, model.sets[g.set] || model.sets[0]);
          const [first, count] = g.lods[Math.min(lod, g.lods.length - 1)];
          pass.drawIndexed(count, draws[i + 2], first, g.base, draws[i + 1]);
        }
        continue;
      }
      const isBlend = (flags & BLEND) !== 0;
      if (isBlend !== blendPhase) continue;
      let p;
      if (flags & GUIDE) p = pipes.guide;
      else if (isBlend) p = pipes.blend;
      else if (flags & TWO_SIDED) p = pipes.two;
      else p = pipes.opaque;
      if (!p) continue;
      if (!own) {
        pass.setVertexBuffer(0, this.vbuf);
        pass.setIndexBuffer(this.ibuf, 'uint32');
        own = true;
        current = null;
      }
      if (p !== current) {
        pass.setPipeline(p);
        current = p;
      }
      const k = draws[i] * 4;
      pass.drawIndexed(m[k + 1], draws[i + 2], m[k], m[k + 2], draws[i + 1]);
    }
    if (!own) {
      pass.setVertexBuffer(0, this.vbuf);
      pass.setIndexBuffer(this.ibuf, 'uint32');
    }
  }

  /**
   * Regroups each street tree kind's instances by camera distance so every level of detail
   * is one instanced draw. The regrouped copies follow the engine's own instances.
   */
  sortTrees(draws, inst, globals) {
    this.treeLod.clear();
    if (!this.modelsReady || this.treeBase < 0) return inst;
    const n = this.engine.meta.sizes.inst;
    let extra = 0;
    for (let i = 0; i < draws.length; i += 4) {
      const k = draws[i] - this.treeBase;
      if (k >= 0 && k < this.treeKinds && this.models.tree(k)) extra += draws[i + 2];
    }
    if (!extra) return inst;
    const total = inst.length + extra * n;
    if (this.scratch.length < total) this.scratch = new Float32Array(Math.ceil(total / (256 * n)) * 256 * n);
    const out = this.scratch;
    out.set(inst);
    let at = inst.length / n;
    const [near, mid] = TREE_RANGE[this.quality] ?? TREE_RANGE[1];
    const cx = globals[48];
    const cy = globals[49];
    const cz = globals[50];
    const lodOf = new Uint8Array(512);
    for (let i = 0; i < draws.length; i += 4) {
      const k = draws[i] - this.treeBase;
      if (k < 0 || k >= this.treeKinds || !this.models.tree(k)) continue;
      const first = draws[i + 1];
      const cnt = draws[i + 2];
      const lods = cnt > lodOf.length ? new Uint8Array(cnt) : lodOf;
      for (let j = 0; j < cnt; j++) {
        const o = (first + j) * n;
        const d = Math.hypot(inst[o + 12] - cx, inst[o + 13] - cy, inst[o + 14] - cz);
        lods[j] = d < near ? 0 : d < mid ? 1 : 2;
      }
      const buckets = [];
      for (let b = 0; b < 3; b++) {
        const start = at;
        for (let j = 0; j < cnt; j++) {
          if (lods[j] !== b) continue;
          out.set(inst.subarray((first + j) * n, (first + j + 1) * n), at * n);
          at++;
        }
        buckets.push([start, at - start]);
      }
      this.treeLod.set(draws[i], buckets);
    }
    return out.subarray(0, total);
  }

  render() {
    if (this.lost) return;
    const { device, engine } = this;
    const globals = engine.globals();
    const g4 = engine.meta.sizes.globals;
    for (let s = 0; s < 5; s++) {
      device.queue.writeBuffer(this.ubuf, s * SLOT_STRIDE, globals, s * g4, g4);
    }
    let inst = engine.inst();
    const draws = engine.draws();
    inst = this.sortTrees(draws, inst, globals);
    const count = inst.length / engine.meta.sizes.inst;
    if (count > this.instCap) {
      this.instCap = Math.ceil(count / 256) * 256;
      this.instBuf.destroy();
      this.instBuf = device.createBuffer({ size: this.instCap * this.instBytes, usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_DST });
      this.makeInstBG();
    }
    if (inst.length) device.queue.writeBuffer(this.instBuf, 0, inst);
    const hud = engine.hud();
    this.survey(draws, inst, globals, hud);
    const enc = device.createCommandEncoder();

    // --- Shadow map.
    {
      const pass = enc.beginRenderPass({
        colorAttachments: [],
        depthStencilAttachment: { view: this.shadowView, depthClearValue: 1, depthLoadOp: 'clear', depthStoreOp: 'store' },
      });
      pass.setBindGroup(0, this.bgShadow);
      pass.setBindGroup(1, this.bgInst);
      pass.setVertexBuffer(0, this.vbuf);
      pass.setIndexBuffer(this.ibuf, 'uint32');
      this.drawList(pass, draws, PASS_SHADOW, this.pipes.shadow, false, 2);
      pass.end();
    }

    // --- Mirrors (only while sitting in the vehicle).
    if (hud[HUD.MIRRORS] > 0.5) {
      const pass = enc.beginRenderPass({
        colorAttachments: [{ view: this.mirrorView, clearValue: { r: 0, g: 0, b: 0, a: 1 }, loadOp: 'clear', storeOp: 'store' }],
        depthStencilAttachment: { view: this.mirrorDepthView, depthClearValue: 0, depthLoadOp: 'clear', depthStoreOp: 'discard' },
      });
      pass.setBindGroup(1, this.bgInst);
      pass.setVertexBuffer(0, this.vbuf);
      pass.setIndexBuffer(this.ibuf, 'uint32');
      const rects = [
        [0, 0, MIRROR_W, MIRROR_H / 2],
        [0, MIRROR_H / 2, MIRROR_W / 2, MIRROR_H / 2],
        [MIRROR_W / 2, MIRROR_H / 2, MIRROR_W / 2, MIRROR_H / 2],
      ];
      for (let k = 0; k < 3; k++) {
        const [x, y, w, h] = rects[k];
        pass.setViewport(x, y, w, h, 0, 1);
        pass.setScissorRect(x, y, w, h);
        pass.setBindGroup(0, this.bgMirror[k]);
        pass.setPipeline(this.pipes.mirror.sky);
        pass.draw(3);
        this.drawList(pass, draws, PASS_MIRROR, this.pipes.mirror, false, 1);
        this.drawList(pass, draws, PASS_MIRROR, this.pipes.mirror, true, 1);
      }
      pass.end();
    }

    // --- Main view.
    {
      const target = this.ctx.getCurrentTexture().createView();
      const color =
        this.samples > 1
          ? { view: this.msaaView, resolveTarget: target, loadOp: 'clear', storeOp: 'discard', clearValue: { r: 0, g: 0, b: 0, a: 1 } }
          : { view: target, loadOp: 'clear', storeOp: 'store', clearValue: { r: 0, g: 0, b: 0, a: 1 } };
      const pass = enc.beginRenderPass({
        colorAttachments: [color],
        depthStencilAttachment: { view: this.depthView, depthClearValue: 0, depthLoadOp: 'clear', depthStoreOp: 'discard' },
      });
      pass.setBindGroup(0, this.bgMain);
      pass.setBindGroup(1, this.bgInst);
      pass.setVertexBuffer(0, this.vbuf);
      pass.setIndexBuffer(this.ibuf, 'uint32');
      pass.setPipeline(this.pipes.main.sky);
      pass.draw(3);
      this.drawList(pass, draws, PASS_MAIN, this.pipes.main, false, 0);
      if (this.grass.ready) {
        this.grass.draw(pass);
        pass.setVertexBuffer(0, this.vbuf);
        pass.setIndexBuffer(this.ibuf, 'uint32');
      }
      this.drawList(pass, draws, PASS_MAIN, this.pipes.main, true, 0);
      pass.end();
    }
    device.queue.submit([enc.finish()]);
  }

  destroy() {
    this.closing = true;
    this.lost = true;
    this.models?.destroy();
    this.grass?.destroy();
    for (const t of [this.shadowTex, this.mirrorTex, this.mirrorDepth, this.dummyTex, this.atlasTex, this.depthTex, this.msaaTex]) t?.destroy();
    for (const b of [this.vbuf, this.ibuf, this.ubuf, this.instBuf]) b?.destroy();
    this.device.destroy();
  }
}
