// Forward renderer on raw WebGPU: shadow map, mirror views, MSAA main view.
// The engine supplies camera uniforms, an instance array and a draw list every frame.

import { SCENE_WGSL, SHADOW_WGSL, SKY_WGSL } from './shaders.js';
import { paintAtlas, uploadWithMips } from './atlas.js';
import { HUD } from './engine.js';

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
   * @param {{ quality?: number, onLost?: (info: GPUDeviceLostInfo) => void }} [opts]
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
    device.lost.then((info) => {
      this.lost = true;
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
    const alpha = {
      color: { srcFactor: 'src-alpha', dstFactor: 'one-minus-src-alpha' },
      alpha: { srcFactor: 'one', dstFactor: 'one-minus-src-alpha' },
    };
    const scenePipe = (format, samples, cull, blend, depthWrite) =>
      device.createRenderPipelineAsync({
        layout: layoutScene,
        vertex: { module: scene, entryPoint: 'vs', buffers: [VERTEX_LAYOUT] },
        fragment: { module: scene, entryPoint: 'fs', targets: [{ format, blend: blend ? alpha : undefined }] },
        primitive: { topology: 'triangle-list', cullMode: cull, frontFace: 'ccw' },
        depthStencil: { format: 'depth32float', depthWriteEnabled: depthWrite, depthCompare: 'greater' },
        multisample: { count: samples },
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
      return { opaque, two, blend, guide, sky: skyP };
    };
    const [main, mirror, shadowPipe] = await Promise.all([
      set(this.viewFormat, this.samples),
      set('rgba8unorm-srgb', 1),
      device.createRenderPipelineAsync({
        layout: layoutShadow,
        vertex: { module: shadow, entryPoint: 'vs', buffers: [VERTEX_LAYOUT] },
        primitive: { topology: 'triangle-list', cullMode: 'none' },
        depthStencil: {
          format: 'depth32float',
          depthWriteEnabled: true,
          depthCompare: 'less',
          depthBias: 2,
          depthBiasSlopeScale: 2.5,
        },
      }),
    ]);
    this.pipes = { main, mirror, shadow: shadowPipe };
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

  drawList(pass, draws, mask, pipes, blendPhase) {
    const m = this.meshes;
    let current = null;
    for (let i = 0; i < draws.length; i += 4) {
      const flags = draws[i + 3];
      if (!(flags & mask)) continue;
      const isBlend = (flags & BLEND) !== 0;
      if (isBlend !== blendPhase) continue;
      let p;
      if (!pipes) p = null;
      else if (flags & GUIDE) p = pipes.guide;
      else if (isBlend) p = pipes.blend;
      else if (flags & TWO_SIDED) p = pipes.two;
      else p = pipes.opaque;
      if (p && p !== current) {
        pass.setPipeline(p);
        current = p;
      }
      const k = draws[i] * 4;
      pass.drawIndexed(m[k + 1], draws[i + 2], m[k], m[k + 2], draws[i + 1]);
    }
  }

  render() {
    if (this.lost) return;
    const { device, engine } = this;
    const globals = engine.globals();
    const g4 = engine.meta.sizes.globals;
    for (let s = 0; s < 5; s++) {
      device.queue.writeBuffer(this.ubuf, s * SLOT_STRIDE, globals, s * g4, g4);
    }
    const inst = engine.inst();
    const count = inst.length / engine.meta.sizes.inst;
    if (count > this.instCap) {
      this.instCap = Math.ceil(count / 256) * 256;
      this.instBuf.destroy();
      this.instBuf = device.createBuffer({ size: this.instCap * this.instBytes, usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_DST });
      this.makeInstBG();
    }
    if (inst.length) device.queue.writeBuffer(this.instBuf, 0, inst);
    const draws = engine.draws();
    const hud = engine.hud();
    const enc = device.createCommandEncoder();

    // --- Shadow map.
    {
      const pass = enc.beginRenderPass({
        colorAttachments: [],
        depthStencilAttachment: { view: this.shadowView, depthClearValue: 1, depthLoadOp: 'clear', depthStoreOp: 'store' },
      });
      pass.setPipeline(this.pipes.shadow);
      pass.setBindGroup(0, this.bgShadow);
      pass.setBindGroup(1, this.bgInst);
      pass.setVertexBuffer(0, this.vbuf);
      pass.setIndexBuffer(this.ibuf, 'uint32');
      this.drawList(pass, draws, PASS_SHADOW, null, false);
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
        this.drawList(pass, draws, PASS_MIRROR, this.pipes.mirror, false);
        this.drawList(pass, draws, PASS_MIRROR, this.pipes.mirror, true);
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
      this.drawList(pass, draws, PASS_MAIN, this.pipes.main, false);
      this.drawList(pass, draws, PASS_MAIN, this.pipes.main, true);
      pass.end();
    }
    device.queue.submit([enc.finish()]);
  }

  destroy() {
    this.closing = true;
    this.lost = true;
    for (const t of [this.shadowTex, this.mirrorTex, this.mirrorDepth, this.dummyTex, this.atlasTex, this.depthTex, this.msaaTex]) t?.destroy();
    for (const b of [this.vbuf, this.ibuf, this.ubuf, this.instBuf]) b?.destroy();
    this.device.destroy();
  }
}
