// Game entry: owns the frame loop and connects engine, renderer, input, sound and UI.

import { CMD, HUD, MODE, loadEngine, stepsFor } from './engine.js';
import { Renderer, webgpuSupported } from './renderer.js';
import { Input } from './input.js';
import { Sound } from './audio.js';
import { UI } from './ui.js';
import { boardOf } from './ranking.js';
import * as store from '../store.js';
import { enterFullscreen, isFullscreen, leaveFullscreen } from '../fullscreen.js';

const LOOK_SCALE = 0.005; // radians per dragged pixel

class Game {
  /**
   * @param {{ strings: Record<string, string>, lang: string, wasmUrl: string, appName: string, onExit?: () => void }} opts
   */
  constructor(opts) {
    this.opts = opts;
    const strings = opts.strings;
    this.t = (key, vars) => {
      let s = Object.prototype.hasOwnProperty.call(strings, key) ? strings[key] : key;
      if (vars) for (const k of Object.keys(vars)) s = s.replace(`{${k}}`, String(vars[k]));
      return s;
    };
    this.paused = false;
    this.driving = false;
    this.frameNo = 0;
    this.lastT = 0;
    this.prev = { mode: -1, step: -1, engine: 0, cam: -1, route: -1, vehicle: -1 };
    this.resultT = 0;
    this.resultShown = false;
    this.tiltSince = 0;
    this.destroyed = false;
    this.abort = new AbortController();

    const root = document.createElement('div');
    root.className = 'wd-game';
    root.lang = opts.lang;
    root.dataset.mode = 'load';
    root.dataset.lesson = '0';
    root.setAttribute('role', 'application');
    // While driving the keyboard belongs to the game as a whole, not to one of its buttons.
    root.tabIndex = -1;
    root.setAttribute('aria-label', opts.appName);
    const canvas = document.createElement('canvas');
    canvas.className = 'wd-canvas';
    canvas.setAttribute('aria-hidden', 'true');
    root.append(canvas);
    this.root = root;
    this.canvas = canvas;
    this.touch = matchMedia('(pointer: coarse)').matches;
    root.dataset.touch = this.touch ? '1' : '0';

    // Everything behind the game is switched off while it runs.
    this.inerted = [];
    for (const el of document.body.children) {
      if (!el.inert) {
        el.inert = true;
        this.inerted.push(el);
      }
    }
    document.documentElement.classList.add('wd-playing');
    document.body.append(root);

    // From here on the page behind is switched off, so a failure must hand it back.
    try {
      this.sound = new Sound();
      this.host = this.makeHost();
      this.ui = new UI(root, this.t, this.host);
      this.input = new Input(root, {
        command: (code, arg) => this.command(code, arg),
        pause: () => this.togglePause(),
        isForced: () => this.forced,
      });
      this.input.enabled = false;
      this.forced = false;
      this.layout();
    } catch (err) {
      this.exit();
      throw err;
    }

    const o = { signal: this.abort.signal };
    addEventListener('resize', () => this.layout(), o);
    document.addEventListener('visibilitychange', () => this.onVisibility(), o);
    document.addEventListener('fullscreenchange', () => this.onFullscreen(), o);
    document.addEventListener('webkitfullscreenchange', () => this.onFullscreen(), o);
    root.addEventListener('contextmenu', (e) => e.preventDefault(), o);
    root.addEventListener(
      'pointerdown',
      (e) => {
        // The first touch anywhere unlocks audio; a finger also switches to touch controls.
        this.sound.start();
        if (e.pointerType === 'touch' && !this.touch) this.setTouch(true);
      },
      { capture: true, signal: this.abort.signal },
    );
    addEventListener(
      'keydown',
      (e) => {
        this.sound.start();
        if (this.touch && !matchMedia('(pointer: coarse)').matches && /^(Arrow|Key[WASD]$)/.test(e.code) && this.driving) this.setTouch(false);
      },
      o,
    );
    this.frame = this.frame.bind(this);
  }

  makeHost() {
    return {
      appName: this.opts.appName,
      command: (code, arg) => this.command(code, arg),
      pause: () => this.togglePause(),
      resume: () => this.resume(),
      restart: (demo) => this.restart(demo),
      next: () => this.next(),
      toMenu: () => this.toMenu(),
      takeOver: () => this.restart(false),
      start: (sel, demo) => this.start(sel, demo),
      exit: () => this.exit(),
      selectVehicle: (d) => this.selectVehicle(d),
      setPaint: (i) => this.setPaint(i),
      settings: () => store.settings(),
      setSetting: (k, v) => this.setSetting(k, v),
      settingsClosed: () => {},
      steerMode: () => this.steerMode,
      calibrate: () => {
        this.input.calibrateTilt();
        this.sound.cue('click');
      },
      cue: (name) => this.sound.cue(name),
    };
  }

  // --- Start-up ---------------------------------------------------------------------------

  async boot() {
    const t = this.t;
    if (!webgpuSupported()) {
      this.ui.showError(t('err.webgpu'), false);
      return;
    }
    const s = store.settings();
    try {
      this.engine = await loadEngine(this.opts.wasmUrl);
    } catch {
      if (!this.destroyed) this.ui.showError(t('err.load'), true);
      return;
    }
    if (this.destroyed) return;
    try {
      this.renderer = await this.createRenderer(clampInt(s.quality, 0, 2, 1));
    } catch (e) {
      if (!this.destroyed) this.ui.showError(t(String(e && e.message).startsWith('webgpu') ? 'err.webgpu' : 'err.load'), false);
      return;
    }
    if (this.destroyed) {
      this.renderer.destroy();
      return;
    }
    const { x, meta } = this.engine;
    this.meta = meta;
    this.ui.build(meta, this.input);
    this.input.bindLook(this.canvas);
    this.input.sens = clampNum(s.sens, 0.5, 2, 1);
    this.sound.setVolume(clampNum(s.volume, 0, 1, 0.7));
    x.set_env(clampInt(s.env, 0, 3, 0));
    // Saved body colours, then the saved vehicle.
    meta.vehicles.forEach((v, i) => {
      const p = s.paint[v.key];
      if (Number.isInteger(p) && p >= 0) {
        const c = this.ui.paint(p);
        x.select_vehicle(i);
        x.set_paint(c[0], c[1], c[2]);
      }
    });
    this.vehicle = clampInt(s.vehicle, 0, meta.vehicles.length - 1, 0);
    x.select_vehicle(this.vehicle);
    x.to_menu();
    this.applySteer(s.steer, false);
    this.refreshMenu();
    this.ro = new ResizeObserver(() => this.renderer && this.renderer.resize());
    this.ro.observe(this.canvas);
    this.renderer.resize();
    this.lastT = performance.now();
    this.raf = requestAnimationFrame(this.frame);
    this.ui.focusView(true);
  }

  createRenderer(quality) {
    return Renderer.create(this.canvas, this.engine, {
      quality,
      modelsUrl: this.opts.modelsUrl,
      onLost: () => {
        if (!this.destroyed) this.ui.showError(this.t('err.lost'), true);
      },
    });
  }

  // --- Layout, fullscreen, visibility -------------------------------------------------------

  layout() {
    // Phones held upright: turn the game instead of asking the player to.
    const forced = this.touch && innerHeight > innerWidth * 1.05;
    if (forced !== this.forced) {
      this.forced = forced;
      this.root.classList.toggle('is-forced', forced);
      this.input.releaseAll();
    }
  }

  setTouch(v) {
    this.touch = v;
    this.input.touch = v;
    this.root.dataset.touch = v ? '1' : '0';
    this.layout();
  }

  onVisibility() {
    if (document.hidden) {
      if (this.driving) this.pause();
      this.sound.suspend();
    } else {
      this.sound.resume();
      this.lastT = performance.now();
      this.keepAwake();
    }
  }

  onFullscreen() {
    // Leaving fullscreen with the system gesture or Esc pauses the drive.
    if (!isFullscreen() && this.driving && this.wasFullscreen) this.pause();
    this.wasFullscreen = isFullscreen();
  }

  async keepAwake() {
    // Tilt steering involves no touches, so the screen would otherwise dim.
    try {
      if (!this.driving || !navigator.wakeLock || (this.wake && !this.wake.released)) return;
      this.wake = await navigator.wakeLock.request('screen');
    } catch {
      // Battery saver or unsupported.
    }
  }

  letSleep() {
    if (this.wake) this.wake.release().catch(() => {});
    this.wake = null;
  }

  // --- Steering mode ----------------------------------------------------------------------

  /** @param {boolean} gesture true when called from a click (sensor permission can be asked) */
  async applySteer(pref, gesture) {
    let mode = pref;
    const sensors = typeof DeviceOrientationEvent !== 'undefined';
    if (mode !== 'tilt' && mode !== 'wheel' && mode !== 'buttons') mode = this.touch && sensors ? 'tilt' : 'wheel';
    if (mode === 'tilt' && !sensors) mode = 'wheel';
    this.setSteerMode(mode);
    if (mode === 'tilt' && gesture) {
      const ok = await this.input.startTilt();
      if (this.destroyed) return;
      if (!ok) this.tiltFailed();
      else this.tiltSince = performance.now();
    } else if (mode !== 'tilt') {
      this.input.stopTilt();
    }
  }

  setSteerMode(mode) {
    this.steerMode = mode;
    this.input.mode = mode;
    if (this.ui.hud) this.ui.setSteerMode(mode);
  }

  tiltFailed() {
    this.input.stopTilt();
    this.setSteerMode('wheel');
    if (this.touch) this.ui.toast(this.t('set.tilt.denied'), 'is-warn', 0, 4200);
  }

  // --- Host actions -------------------------------------------------------------------------

  command(code, arg = 0) {
    if (!this.driving) return;
    const hud = this.engine.hud();
    if (code === CMD.GEAR && arg < 0) {
      // Gamepad: one step along P R N D.
      const g = hud[HUD.GEAR];
      arg = arg === -2 ? Math.min(3, g + 1) : Math.max(0, g - 1);
      if (arg === g) return;
    }
    this.engine.x.command(code, arg);
    if (code !== CMD.HORN) this.sound.cue('click');
  }

  togglePause() {
    if (this.ui.modalOpen) {
      if (!this.ui.modalSticky) this.ui.closeModal(true);
      return;
    }
    if (this.driving) this.pause();
  }

  pause() {
    if (!this.driving || this.ui.modalOpen) return;
    const hud = this.engine.hud();
    this.paused = true;
    this.setDriving(false);
    this.engine.x.set_paused(1);
    this.ui.openPause(hud[HUD.MODE] === MODE.LESSON);
  }

  resume() {
    this.ui.closeModal();
    if (!this.paused) return;
    this.paused = false;
    this.engine.x.set_paused(0);
    this.setDriving(true);
    this.lastT = performance.now();
    if (this.touch) enterFullscreen();
    this.applySteer(store.settings().steer, true);
  }

  unpause() {
    this.ui.closeModal();
    this.paused = false;
    this.engine.x.set_paused(0);
    this.resultShown = false;
    this.resultT = 0;
  }

  toMenu() {
    this.unpause();
    this.setDriving(false);
    // The player may have walked to another vehicle in free drive.
    const v = Math.round(this.engine.hud()[HUD.VEHICLE]);
    if (v >= 0 && v < this.meta.vehicles.length) this.vehicle = v;
    this.engine.x.to_menu();
    this.engine.x.select_vehicle(this.vehicle);
    store.setSetting('vehicle', this.vehicle);
    this.refreshMenu();
    this.letSleep();
    this.ui.focusView(true);
  }

  start(sel, demo) {
    if (!this.engine || this.paused) return;
    const { x } = this.engine;
    this.sound.start();
    if (sel < 0) x.start_free();
    else if (!x.start_lesson(sel, demo ? 1 : 0)) return;
    this.unpause();
    this.setDriving(true); // controls are live before the next frame is drawn
    this.ui.focusView(false);
    x.command(CMD.CAMERA, clampInt(store.settings().cam, 0, 2, 0));
    this.sound.setVehicle(this.meta.vehicles[this.vehicle]);
    this.lastT = performance.now();
    enterFullscreen();
    this.applySteer(store.settings().steer, true);
  }

  restart(demo) {
    if (!this.engine) return;
    const hud = this.engine.hud();
    const id = Math.round(hud[HUD.LESSON]);
    if (id < 0) return;
    const keepDemo = demo === undefined ? hud[HUD.DEMO] > 0.5 : demo;
    const cam = Math.round(hud[HUD.CAM]);
    this.unpause();
    this.engine.x.start_lesson(id, keepDemo ? 1 : 0);
    this.engine.x.command(CMD.CAMERA, cam);
    this.setDriving(true);
    this.ui.focusView(false);
    this.lastT = performance.now();
    if (this.touch) enterFullscreen();
  }

  next() {
    const hud = this.engine.hud();
    const veh = Math.round(hud[HUD.VEHICLE]);
    const cur = Math.round(hud[HUD.LESSON]);
    const i = this.meta.lessons.findIndex((l, n) => n > cur && stepsFor(this.meta, veh, n));
    if (i < 0) {
      this.toMenu();
      return;
    }
    const cam = Math.round(hud[HUD.CAM]);
    this.unpause();
    this.engine.x.start_lesson(i, 0);
    this.engine.x.command(CMD.CAMERA, cam);
    this.setDriving(true);
    this.ui.select(i);
    this.lastT = performance.now();
  }

  selectVehicle(delta) {
    const n = this.meta.vehicles.length;
    this.vehicle = (this.vehicle + delta + n) % n;
    this.engine.x.select_vehicle(this.vehicle);
    store.setSetting('vehicle', this.vehicle);
    this.sound.cue('click');
    this.refreshMenu();
  }

  setPaint(i) {
    const s = store.settings();
    const key = this.meta.vehicles[this.vehicle].key;
    const c = this.ui.paint(i);
    this.engine.x.set_paint(c[0], c[1], c[2]);
    store.setSetting('paint', { ...s.paint, [key]: i });
    this.sound.cue('click');
    this.refreshMenu();
  }

  refreshMenu() {
    const s = store.settings();
    const p = s.paint[this.meta.vehicles[this.vehicle].key];
    this.ui.setMenuState({
      vehicle: this.vehicle,
      paint: Number.isInteger(p) ? p : -1,
      best: (key, large) => store.bestFor(key, large),
      user: store.user(),
    });
  }

  setSetting(key, value) {
    store.setSetting(key, value);
    if (key === 'steer') this.applySteer(value, true);
    else if (key === 'sens') this.input.sens = clampNum(value, 0.5, 2, 1);
    else if (key === 'env') this.engine.x.set_env(clampInt(value, 0, 3, 0));
    else if (key === 'volume') this.sound.setVolume(clampNum(value, 0, 1, 0.7));
    else if (key === 'quality') this.setQuality(clampInt(value, 0, 2, 1));
  }

  async setQuality(q) {
    this.wantQuality = q;
    if (this.swapping || !this.renderer || this.renderer.quality === q) return;
    this.swapping = true;
    try {
      // The setting can change again while a renderer is being built: carry on until the one
      // in place is the one asked for last.
      while (!this.destroyed && (!this.renderer || this.renderer.quality !== this.wantQuality)) {
        const old = this.renderer;
        this.renderer = null;
        old?.destroy();
        const r = await this.createRenderer(this.wantQuality);
        if (this.destroyed) {
          r.destroy();
          break;
        }
        this.renderer = r;
        r.resize();
      }
    } catch {
      if (!this.destroyed) this.ui.showError(this.t('err.lost'), true);
    }
    this.swapping = false;
  }

  exit() {
    if (this.destroyed) return;
    this.destroyed = true;
    cancelAnimationFrame(this.raf);
    this.abort.abort();
    if (this.ro) this.ro.disconnect();
    this.letSleep();
    // Each part may be missing when start-up failed half way; none may keep the rest from going.
    for (const part of [this.input, this.sound, this.renderer, this.ui]) {
      try {
        if (part) part.destroy();
      } catch {
        // keep tearing down
      }
    }
    this.root.remove();
    for (const el of this.inerted) el.inert = false;
    document.documentElement.classList.remove('wd-playing');
    leaveFullscreen();
    if (this.opts.onExit) this.opts.onExit();
  }

  // --- Frame --------------------------------------------------------------------------------

  setDriving(v) {
    if (v === this.driving) return;
    this.driving = v;
    this.input.enabled = v;
    this.input.releaseAll();
    // Menus and dialogs need the mouse pointer back.
    if (!v) this.input.unlockPointer();
    if (v) this.keepAwake();
  }

  frame(now) {
    this.raf = requestAnimationFrame(this.frame);
    const ms = now - this.lastT;
    this.lastT = now;
    const r = this.renderer;
    if (!r || r.lost) return;
    const dt = Math.min(0.1, Math.max(0, ms / 1000));
    const { x } = this.engine;
    let hud = this.engine.hud();
    const inp = this.input.update(dt, hud[HUD.SPEED]);
    if (this.driving) x.set_input(inp.steer, inp.throttle, inp.brake, inp.walkF, inp.walkS, inp.run, inp.lift || 0);
    else x.set_input(0, 0, 0, 0, 0, 0, 0);
    if (!this.paused && (inp.lookDx || inp.lookDy)) x.look(inp.lookDx * LOOK_SCALE, inp.lookDy * LOOK_SCALE);

    x.frame(dt, r.aspect);
    hud = this.engine.hud(); // the engine's memory may have grown
    const mode = hud[HUD.MODE];
    this.setDriving(!this.paused && !this.ui.modalOpen && (mode === MODE.LESSON || mode === MODE.FREE));
    r.render();
    this.ui.update(hud, this.frameNo++);
    this.sound.update(hud, this.driving);
    this.track(hud, dt);
    if (ms < 250) r.adapt(ms);
  }

  /** React to state changes reported by the engine. */
  track(hud, dt) {
    const p = this.prev;
    const mode = hud[HUD.MODE];
    const route = hud[HUD.ROUTE_VER];
    if (route !== p.route) {
      p.route = route;
      this.ui.setRoute(this.engine.route());
    }
    if (mode === MODE.LESSON) {
      const step = hud[HUD.STEP];
      if (p.mode === MODE.LESSON && step > p.step) this.sound.cue('step');
      p.step = step;
    } else {
      p.step = -1;
    }
    if (mode !== MODE.MENU) {
      const engineOn = hud[HUD.ENGINE];
      if (engineOn > p.engine && this.driving && hud[HUD.EV_MODE] < 0.5) this.sound.cue('start');
      p.engine = engineOn;
      const cam = Math.round(hud[HUD.CAM]);
      if (cam !== p.cam) {
        if (p.cam >= 0 && this.driving) store.setSetting('cam', cam);
        p.cam = cam;
      }
      const veh = Math.round(hud[HUD.VEHICLE]);
      if (veh !== p.vehicle) {
        p.vehicle = veh;
        this.sound.setVehicle(this.meta.vehicles[veh]);
      }
    }
    // Tilt steering that never delivers a reading (no sensor, permission dismissed).
    if (this.steerMode === 'tilt' && this.driving && this.tiltSince && !this.input.tilt.ok && performance.now() - this.tiltSince > 2500) {
      this.tiltSince = 0;
      this.tiltFailed();
    }
    if (mode === MODE.RESULT && !this.resultShown) {
      this.resultT += dt;
      if (this.resultT > 0.9) this.showResult(hud);
    }
    p.mode = mode;
  }

  showResult(hud) {
    this.resultShown = true;
    const demo = hud[HUD.DEMO] > 0.5;
    const passed = hud[HUD.PASSED] > 0.5;
    const failed = hud[HUD.FAILED] > 0.5;
    const score = Math.round(hud[HUD.SCORE]);
    const time = hud[HUD.TIME];
    const cur = Math.round(hud[HUD.LESSON]);
    const lesson = this.meta.lessons[cur];
    const large = !!this.meta.vehicles[Math.round(hud[HUD.VEHICLE])].large;
    const n = Math.round(hud[HUD.LOG_LEN]);
    const raw = this.engine.log(n);
    const log = [];
    for (let i = 0; i < n; i++) log.push([raw[i * 2], raw[i * 2 + 1]]);
    let best = false;
    if (!demo && lesson) {
      // A run that was stopped (crash, red light, off the course) has no score worth keeping.
      if (!failed) best = store.saveResult(lesson.key, large, score, passed, time);
      this.sound.cue(passed ? 'pass' : 'fail');
      this.refreshMenu();
    }
    const hasNext = this.meta.lessons.some((l, i) => i > cur && stepsFor(this.meta, Math.round(hud[HUD.VEHICLE]), i));
    // A pass can go on the online ranking; the result screen asks for a name the first time.
    const ranked = !demo && lesson && passed && !failed ? { board: boardOf(lesson.key, large), lesson: cur, large, score, time } : null;
    this.ui.showResult({ demo, passed, failed, score, time, log, best, hasNext, ranked });
  }
}

function clampNum(v, lo, hi, fallback) {
  const n = Number(v);
  return Number.isFinite(n) ? Math.min(hi, Math.max(lo, n)) : fallback;
}

function clampInt(v, lo, hi, fallback) {
  const n = Number(v);
  return Number.isInteger(n) && n >= lo && n <= hi ? n : fallback;
}

/**
 * Create the game on top of the page. Resolves once it is running (or showing an error).
 * @param {{ strings: Record<string, string>, lang: string, wasmUrl: string, appName: string, onExit?: () => void }} opts
 */
export async function startGame(opts) {
  const game = new Game(opts);
  try {
    await game.boot();
  } catch (err) {
    game.exit(); // gives the page back; the caller reports the failure
    throw err;
  }
  return { exit: () => game.exit(), refreshUser: () => game.engine && game.meta && game.refreshMenu() };
}
