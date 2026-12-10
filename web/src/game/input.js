// Player input: keyboard, touch (wheel, buttons, pedals, joystick), device tilt and gamepad.
// Everything is reduced to one state object per frame.

import { CMD } from './engine.js';

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const approach = (v, target, rate, dt) => (v < target ? Math.min(target, v + rate * dt) : Math.max(target, v - rate * dt));

const KEY_COMMANDS = {
  KeyE: ['ENGINE', 0],
  KeyB: ['BELT', 0],
  KeyP: ['PBRAKE', 0],
  Digit1: ['GEAR', 0],
  Digit2: ['GEAR', 1],
  Digit3: ['GEAR', 2],
  Digit4: ['GEAR', 3],
  KeyZ: ['SIGNAL', 1],
  KeyX: ['SIGNAL', -1],
  Comma: ['SIGNAL', 1],
  Period: ['SIGNAL', -1],
  KeyH: ['HAZARD', 0],
  KeyL: ['LIGHTS', 0],
  KeyK: ['HORN', 0],
  KeyC: ['CAMERA', -1],
  KeyF: ['EXIT', 0],
  KeyR: ['RESET', 0],
  KeyG: ['BEACON', 0],
};

export class Input {
  /**
   * @param {HTMLElement} root  game container (may be rotated by CSS in forced landscape)
   * @param {{ command: (code: number, arg: number) => void, pause: () => void, isForced: () => boolean }} host
   */
  constructor(root, host) {
    this.root = root;
    this.host = host;
    this.keys = new Set();
    this.mode = 'wheel'; // tilt | wheel | buttons
    this.sens = 1;
    this.touch = matchMedia('(pointer: coarse)').matches;
    this.kSteer = 0;
    this.kThrottle = 0;
    this.kBrake = 0;
    this.wheelAngle = 0; // radians, + = clockwise (right)
    this.wheelGrab = null;
    this.btnSteer = 0;
    this.pedal = { accel: 0, brake: 0, up: 0, down: 0 };
    this.stick = { x: 0, y: 0, id: null, ox: 0, oy: 0 };
    this.run = false;
    this.lookId = null;
    this.lookLast = null;
    this.lookDx = 0;
    this.lookDy = 0;
    this.tilt = { ok: false, raw: 0, zero: 0, value: 0, seen: 0 };
    this.padPrev = [];
    this.enabled = true;
    this.abort = new AbortController();
    const o = { signal: this.abort.signal };
    addEventListener('keydown', (e) => this.onKey(e, true), o);
    addEventListener('keyup', (e) => this.onKey(e, false), o);
    addEventListener('blur', () => this.releaseAll(), o);
    document.addEventListener('visibilitychange', () => document.hidden && this.releaseAll(), o);
  }

  destroy() {
    this.unlockPointer();
    this.abort.abort();
    this.stopTilt();
  }

  releaseAll() {
    this.keys.clear();
    this.pedal.accel = 0;
    this.pedal.brake = 0;
    this.pedal.up = 0;
    this.pedal.down = 0;
    this.btnSteer = 0;
    this.wheelGrab = null;
    this.stick.id = null;
    this.stick.x = 0;
    this.stick.y = 0;
    this.lookId = null;
  }

  /** Client coordinates to the game container's own coordinate system. */
  local(e) {
    if (this.host.isForced()) return { x: e.clientY, y: innerWidth - e.clientX };
    return { x: e.clientX, y: e.clientY };
  }

  onKey(e, down) {
    // A release always counts, whatever is held with it: otherwise letting go of a key while
    // Ctrl, Alt or Cmd is down would leave the car accelerating.
    if (!down) this.keys.delete(e.code);
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    // Esc always reaches the host: it also closes the pause menu and dialogs.
    if (e.code === 'Escape') {
      if (down && !e.repeat) this.host.pause();
      return;
    }
    if (!this.enabled) return;
    const t = e.target;
    if (t instanceof HTMLElement && (t.tagName === 'INPUT' || t.tagName === 'SELECT' || t.tagName === 'TEXTAREA')) return;
    const drive = ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'KeyW', 'KeyA', 'KeyS', 'KeyD', 'Space', 'ShiftLeft', 'ShiftRight', 'KeyU', 'KeyJ', 'PageUp', 'PageDown'];
    if (drive.includes(e.code)) {
      // Leave Space and arrows to a focused button or slider.
      if (t instanceof HTMLElement && t !== document.body && (e.code === 'Space' || e.code.startsWith('Arrow')) && t.closest('.wd-modal')) return;
      if (down) this.keys.add(e.code);
      else this.keys.delete(e.code);
      e.preventDefault();
      return;
    }
    const c = KEY_COMMANDS[e.code];
    if (c && down && !e.repeat) {
      this.host.command(CMD[c[0]], c[1]);
      e.preventDefault();
    }
  }

  // --- Touch controls -------------------------------------------------------------------

  /** Steering wheel: drag around the hub. */
  bindWheel(el) {
    const angleAt = (e) => {
      const r = el.getBoundingClientRect();
      const cx = r.left + r.width / 2;
      const cy = r.top + r.height / 2;
      return Math.atan2(e.clientY - cy, e.clientX - cx);
    };
    el.addEventListener('pointerdown', (e) => {
      el.setPointerCapture(e.pointerId);
      this.wheelGrab = { id: e.pointerId, last: angleAt(e) };
      e.preventDefault();
    });
    el.addEventListener('pointermove', (e) => {
      const g = this.wheelGrab;
      if (!g || g.id !== e.pointerId) return;
      const a = angleAt(e);
      let d = a - g.last;
      if (d > Math.PI) d -= 2 * Math.PI;
      if (d < -Math.PI) d += 2 * Math.PI;
      g.last = a;
      this.wheelAngle = clamp(this.wheelAngle + d, -WHEEL_LOCK, WHEEL_LOCK);
    });
    const up = (e) => {
      if (this.wheelGrab && this.wheelGrab.id === e.pointerId) this.wheelGrab = null;
    };
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
  }

  /** Left / right steering buttons. */
  bindSteerButton(el, dir) {
    const set = (v) => (e) => {
      if (v) el.setPointerCapture(e.pointerId);
      this.btnSteer = v ? dir : this.btnSteer === dir ? 0 : this.btnSteer;
      e.preventDefault();
    };
    el.addEventListener('pointerdown', set(true));
    el.addEventListener('pointerup', set(false));
    el.addEventListener('pointercancel', set(false));
  }

  /** Pedal: pressing higher on the pedal pushes it further. */
  bindPedal(el, name) {
    const value = (e) => {
      const r = el.getBoundingClientRect();
      // In forced landscape the pedal's "up" points to the screen's right.
      const t = this.host.isForced() ? (e.clientX - r.left) / r.width : 1 - (e.clientY - r.top) / r.height;
      return clamp(0.35 + t * 0.85, 0.3, 1);
    };
    let id = null;
    el.addEventListener('pointerdown', (e) => {
      id = e.pointerId;
      el.setPointerCapture(id);
      this.pedal[name] = value(e);
      el.classList.add('is-down');
      e.preventDefault();
    });
    el.addEventListener('pointermove', (e) => {
      if (e.pointerId === id) this.pedal[name] = value(e);
    });
    const up = (e) => {
      if (e.pointerId !== id) return;
      id = null;
      this.pedal[name] = 0;
      el.classList.remove('is-down');
    };
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
  }

  /** Walking joystick. */
  bindStick(el, knob) {
    const s = this.stick;
    const move = (e) => {
      const p = this.local(e);
      const dx = p.x - s.ox;
      const dy = p.y - s.oy;
      const len = Math.hypot(dx, dy);
      const max = 46;
      const k = len > max ? max / len : 1;
      s.x = (dx * k) / max;
      s.y = (-dy * k) / max;
      this.run = len > max * 1.6;
      knob.style.transform = `translate(${dx * k}px, ${dy * k}px)`;
    };
    el.addEventListener('pointerdown', (e) => {
      s.id = e.pointerId;
      el.setPointerCapture(s.id);
      const r = el.getBoundingClientRect();
      const c = this.local({ clientX: r.left + r.width / 2, clientY: r.top + r.height / 2 });
      s.ox = c.x;
      s.oy = c.y;
      move(e);
      e.preventDefault();
    });
    el.addEventListener('pointermove', (e) => e.pointerId === s.id && move(e));
    const up = (e) => {
      if (e.pointerId !== s.id) return;
      s.id = null;
      s.x = 0;
      s.y = 0;
      this.run = false;
      knob.style.transform = '';
    };
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
  }

  /**
   * Looking around. With a mouse a click locks the pointer to the scene and the view then
   * follows the mouse's movement until Esc releases it; touch and pen drag the view.
   */
  bindLook(el) {
    this.lookEl = el;
    const o = { signal: this.abort.signal };
    el.addEventListener(
      'pointerdown',
      (e) => {
        if (e.pointerType === 'mouse') {
          if (e.button === 0 && this.enabled && document.pointerLockElement !== el) this.lockPointer();
          return;
        }
        if (this.lookId !== null) return;
        this.lookId = e.pointerId;
        this.lookLast = this.local(e);
        el.setPointerCapture(e.pointerId);
      },
      o,
    );
    el.addEventListener(
      'pointermove',
      (e) => {
        if (e.pointerId !== this.lookId) return;
        const p = this.local(e);
        this.lookDx += p.x - this.lookLast.x;
        this.lookDy += p.y - this.lookLast.y;
        this.lookLast = p;
      },
      o,
    );
    document.addEventListener(
      'mousemove',
      (e) => {
        if (document.pointerLockElement !== el || !this.enabled) return;
        // Browsers sometimes report one huge jump right after locking.
        if (Math.abs(e.movementX) > 400 || Math.abs(e.movementY) > 400) return;
        this.lookDx += e.movementX;
        this.lookDy += e.movementY;
      },
      o,
    );
    const up = (e) => {
      if (e.pointerId === this.lookId) this.lookId = null;
    };
    el.addEventListener('pointerup', up, o);
    el.addEventListener('pointercancel', up, o);
    el.addEventListener(
      'wheel',
      (e) => {
        this.lookDy += clamp(e.deltaY, -60, 60) * 0.3;
        e.preventDefault();
      },
      { passive: false, signal: this.abort.signal },
    );
  }

  lockPointer() {
    const el = this.lookEl;
    if (!el || !el.requestPointerLock) return;
    try {
      const r = el.requestPointerLock();
      // Newer browsers return a promise that rejects when the lock is refused.
      if (r && typeof r.catch === 'function') r.catch(() => {});
    } catch {
      // Not allowed here (an embedded frame without permission): drag still works.
    }
  }

  unlockPointer() {
    if (document.pointerLockElement && document.pointerLockElement === this.lookEl) document.exitPointerLock();
  }

  // --- Tilt steering --------------------------------------------------------------------

  /** Ask for motion-sensor access (must run inside a user gesture on iOS). */
  async startTilt() {
    if (this.tiltHandler) return true;
    if (typeof DeviceOrientationEvent === 'undefined') return false;
    try {
      if (typeof DeviceOrientationEvent.requestPermission === 'function') {
        const res = await DeviceOrientationEvent.requestPermission();
        if (res !== 'granted') return false;
      }
    } catch {
      return false;
    }
    this.tiltHandler = (e) => this.onOrientation(e);
    addEventListener('deviceorientation', this.tiltHandler);
    return true;
  }

  stopTilt() {
    if (this.tiltHandler) removeEventListener('deviceorientation', this.tiltHandler);
    this.tiltHandler = null;
    this.tilt.ok = false;
  }

  onOrientation(e) {
    if (e.beta === null || e.gamma === null) return;
    const b = (e.beta * Math.PI) / 180;
    const g = (e.gamma * Math.PI) / 180;
    // Direction of gravity in device axes (x right, y towards the top edge).
    const gx = Math.cos(b) * Math.sin(g);
    const gy = -Math.sin(b);
    const so = screen.orientation;
    const angle = ((so ? so.angle : Number(window.orientation) || 0) + (this.host.isForced() ? 90 : 0)) % 360;
    // The same vector along the screen's right and up directions as the player sees them.
    let right;
    let up;
    if (angle === 90) {
      right = -gy;
      up = gx;
    } else if (angle === 270) {
      right = gy;
      up = -gx;
    } else if (angle === 180) {
      right = -gx;
      up = -gy;
    } else {
      right = gx;
      up = gy;
    }
    // Lying flat there is no usable roll angle.
    if (Math.hypot(right, up) < 0.3) return;
    this.tilt.raw = Math.atan2(right, -up);
    this.tilt.ok = true;
    this.tilt.seen = performance.now();
  }

  calibrateTilt() {
    this.tilt.zero = this.tilt.raw;
  }

  // --- Gamepad --------------------------------------------------------------------------

  pollPad(out, dt) {
    const pads = navigator.getGamepads ? navigator.getGamepads() : [];
    let pad = null;
    for (const p of pads) {
      if (p && p.connected && p.mapping === 'standard') {
        pad = p;
        break;
      }
    }
    if (!pad) return;
    const dz = (v) => (Math.abs(v) < 0.12 ? 0 : (v - Math.sign(v) * 0.12) / 0.88);
    const ax = dz(pad.axes[0] || 0);
    const b = (i) => (pad.buttons[i] ? pad.buttons[i].value : 0);
    if (Math.abs(ax) > Math.abs(out.steer)) out.steer = ax;
    out.throttle = Math.max(out.throttle, b(7));
    out.brake = Math.max(out.brake, b(6));
    out.walkS += dz(pad.axes[0] || 0);
    out.walkF += -dz(pad.axes[1] || 0);
    // Pixels of look per second, so the camera turns at the same rate at any frame rate.
    out.lookDx += dz(pad.axes[2] || 0) * 840 * dt;
    out.lookDy += dz(pad.axes[3] || 0) * 600 * dt;
    out.lift += (b(12) > 0.5 ? 1 : 0) - (b(13) > 0.5 ? 1 : 0);
    const map = [
      [2, 'ENGINE', 0],
      [0, 'PBRAKE', 0],
      [1, 'CAMERA', -1],
      [3, 'EXIT', 0],
      [4, 'SIGNAL', 1],
      [5, 'SIGNAL', -1],
      [8, 'BELT', 0],
      [10, 'HORN', 0],
    ];
    const pressed = pad.buttons.map((x) => x.pressed);
    const edge = (i) => pressed[i] && !this.padPrev[i];
    for (const [i, name, arg] of map) if (edge(i)) this.host.command(CMD[name], arg);
    if (edge(12)) this.host.command(CMD.GEAR, -2); // shift towards D
    if (edge(13)) this.host.command(CMD.GEAR, -3); // shift towards P
    if (edge(9)) this.host.pause();
    this.padPrev = pressed;
  }

  // --- Per frame ------------------------------------------------------------------------

  /** @returns {{steer:number, throttle:number, brake:number, walkF:number, walkS:number, run:number, lift:number, lookDx:number, lookDy:number}} */
  update(dt, speedKmh) {
    const k = this.keys;
    const has = (...codes) => codes.some((c) => k.has(c));
    // Keyboard steering eases in and returns to centre; quicker at low speed.
    const target = (has('ArrowRight', 'KeyD') ? 1 : 0) - (has('ArrowLeft', 'KeyA') ? 1 : 0) + this.btnSteer;
    const rate = 1.5 + 2.2 / (1 + speedKmh / 18);
    this.kSteer = approach(this.kSteer, clamp(target, -1, 1), target === 0 ? rate * 1.7 : rate, dt);
    this.kThrottle = approach(this.kThrottle, has('ArrowUp', 'KeyW') ? 1 : 0, has('ArrowUp', 'KeyW') ? 2.4 : 6, dt);
    this.kBrake = approach(this.kBrake, has('ArrowDown', 'KeyS', 'Space') ? 1 : 0, has('ArrowDown', 'KeyS', 'Space') ? 4.5 : 8, dt);

    let steer = this.kSteer;
    if (this.mode === 'wheel') {
      if (!this.wheelGrab) this.wheelAngle = approach(this.wheelAngle, 0, 3.2, dt);
      const w = this.wheelAngle / WHEEL_LOCK;
      if (Math.abs(w) > Math.abs(steer)) steer = w;
    } else if (this.mode === 'tilt' && this.tilt.ok && performance.now() - this.tilt.seen < 1500) {
      let a = this.tilt.raw - this.tilt.zero;
      if (a > Math.PI) a -= 2 * Math.PI;
      if (a < -Math.PI) a += 2 * Math.PI;
      const max = (34 * Math.PI) / 180 / this.sens;
      const dead = 0.025;
      const v = Math.abs(a) < dead ? 0 : (a - Math.sign(a) * dead) / (max - dead);
      this.tilt.value += (clamp(v, -1, 1) - this.tilt.value) * Math.min(1, dt * 14);
      if (Math.abs(this.tilt.value) > Math.abs(steer)) steer = this.tilt.value;
    }

    const out = {
      steer: clamp(steer, -1, 1),
      throttle: Math.max(this.kThrottle, this.pedal.accel),
      brake: Math.max(this.kBrake, this.pedal.brake),
      walkF: (has('ArrowUp', 'KeyW') ? 1 : 0) - (has('ArrowDown', 'KeyS') ? 1 : 0) + this.stick.y,
      walkS: (has('ArrowRight', 'KeyD') ? 1 : 0) - (has('ArrowLeft', 'KeyA') ? 1 : 0) + this.stick.x,
      run: has('ShiftLeft', 'ShiftRight') || this.run ? 1 : 0,
      // Helicopter: climb and descend.
      lift: (has('KeyU', 'PageUp') ? 1 : 0) - (has('KeyJ', 'PageDown') ? 1 : 0) + (this.pedal.up ? 1 : 0) - (this.pedal.down ? 1 : 0),
      lookDx: this.lookDx,
      lookDy: this.lookDy,
    };
    this.lookDx = 0;
    this.lookDy = 0;
    this.pollPad(out, dt);
    out.walkF = clamp(out.walkF, -1, 1);
    out.walkS = clamp(out.walkS, -1, 1);
    out.lift = clamp(out.lift, -1, 1);
    return out;
  }

  /** Steering value shown by the on-screen wheel (-1..1). */
  get wheelVisual() {
    return this.mode === 'wheel' ? this.wheelAngle / WHEEL_LOCK : null;
  }
}

/** How far the on-screen wheel turns to either side. */
export const WHEEL_LOCK = (130 * Math.PI) / 180;
