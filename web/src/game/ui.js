// HUD, menus and dialogs. Plain DOM, built once and updated only when values change.

import { CMD, HUD, MODE, stepsFor } from './engine.js';
import { WHEEL_LOCK } from './input.js';
import * as ranking from './ranking.js';

const ICONS = {
  engine: '<path d="M12 3v9"/><path d="M6.3 6.8a8 8 0 1 0 11.4 0"/>',
  belt: '<circle cx="12" cy="5" r="2.2"/><path d="M7 21v-6.5a5 5 0 0 1 10 0V21"/><path d="M8 10.5 17 19"/>',
  pbrake: '<circle cx="12" cy="12" r="6.5"/><path d="M10.4 15.4V8.6h2.2a2 2 0 0 1 0 4h-2.2"/><path d="M3.2 7a10 10 0 0 0 0 10M20.8 7a10 10 0 0 1 0 10"/>',
  hazard: '<path d="M12 3.5 21.5 20h-19Z"/><path d="M12 9.5 16.3 17H7.7Z"/>',
  lights: '<path d="M13 5.5a6.5 6.5 0 0 0 0 13c1.2 0 2-.6 2-1.6V7.1c0-1-.8-1.6-2-1.6Z"/><path d="M3 8h4M3 12h4M3 16h4"/>',
  horn: '<path d="M4 10v4h3l5 4V6l-5 4Z"/><path d="M15.5 9a4.5 4.5 0 0 1 0 6M18 6.5a8 8 0 0 1 0 11"/>',
  camera: '<path d="M4 8.5A1.5 1.5 0 0 1 5.5 7H8l1.4-2h5.2L16 7h2.5A1.5 1.5 0 0 1 20 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 17.500Z"/><circle cx="12" cy="13" r="3.3"/>',
  pause: '<path d="M8.5 5.5v13M15.5 5.5v13"/>',
  beacon: '<path d="M7.5 17v-4.5a4.5 4.5 0 0 1 9 0V17"/><path d="M5 17h14v3H5Z"/><path d="M12 3v2M4.5 6.5 6 8M19.500 6.500 18 8"/>',
  up: '<path d="m6 14 6-6 6 6"/>',
  down: '<path d="m6 10 6 6 6-6"/>',
  left: '<path d="M11 5 4 12l7 7v-4.2h9V9.200h-9Z"/>',
  right: '<path d="m13 5 7 7-7 7v-4.2H4V9.200h9Z"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.400 13.500a7.600 7.600 0 0 0 0-3l2-1.500-2-3.400-2.300.9a7.600 7.600 0 0 0-2.600-1.500L14 2.500h-4l-.500 2.500a7.600 7.600 0 0 0-2.600 1.500l-2.300-.9-2 3.400 2 1.500a7.600 7.600 0 0 0 0 3l-2 1.500 2 3.400 2.300-.9a7.600 7.600 0 0 0 2.600 1.500l.500 2.500h4l.500-2.500a7.600 7.600 0 0 0 2.600-1.500l2.300.9 2-3.400Z"/>',
  close: '<path d="M6 6l12 12M18 6 6 18"/>',
  trophy: '<path d="M8 4h8v5a4 4 0 0 1-8 0Z"/><path d="M8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4"/><path d="M12 13v4M8.5 20h7l-.8-3h-5.4Z"/>',
  prev: '<path d="m14.500 5.500-6.500 6.500 6.500 6.500"/>',
  next: '<path d="m9.500 5.500 6.500 6.500-6.500 6.500"/>',
  door: '<path d="M6 21V4.500A1.500 1.500 0 0 1 7.500 3h9A1.500 1.500 0 0 1 18 4.500V21"/><path d="M4 21h16"/><circle cx="14.500" cy="12.500" r=".8"/>',
  reset: '<path d="M4 12a8 8 0 1 0 2.600-5.900"/><path d="M4 4v4.500h4.500"/>',
  walk: '<circle cx="13" cy="4.500" r="1.800"/><path d="m9 21 2.500-6-2-2.500 1-5 3.500 1 2 3 3 1"/><path d="m6.500 12 1.500-3.500 2.500-1"/><path d="m13.500 15 2.500 2.500 1 3.500"/>',
  run: '<circle cx="15" cy="4.500" r="1.800"/><path d="m5 20 4-1.500 2-4.500-2-3 2.500-3.500 3.500 1 2 3h3.500"/><path d="m11 14.500 4 1.500 1 5"/><path d="M4.500 11 8 8l3.500-.5"/>',
};

const LEAF =
  '<svg viewBox="0 0 32 32" aria-hidden="true"><path fill="#f6c21c" d="M4 5.500 16 10v18L4 20.500Z"/><path fill="#37c37d" d="M28 5.500 16 10v18l12-7.500Z"/></svg>';

const PAINTS = [
  [0.92, 0.93, 0.95, '#f2f3f5'],
  [0.5, 0.52, 0.55, '#b4b8bd'],
  [0.03, 0.03, 0.035, '#22242a'],
  [0.62, 0.03, 0.04, '#cc2a2d'],
  [0.03, 0.2, 0.62, '#1f6fd0'],
  [0.03, 0.33, 0.2, '#1e9a6d'],
  [0.98, 0.83, 0.3, '#f7dd6a'],
  [0.9, 0.35, 0.05, '#f08a2c'],
];

/** Which control a lesson step asks for (shown with a pulsing outline). */
const STEP_HINTS = {
  belt: 'belt',
  brake: 'brake',
  engine: 'engine',
  engine_off: 'engine',
  gear_d: 'gear3',
  gear_r: 'gear1',
  gear_p: 'gear0',
  pbrake_off: 'pbrake',
  pbrake_on: 'pbrake',
  hill_pbrake: 'pbrake',
  signal_r: 'sigR',
};

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v === false || v === null || v === undefined) continue;
      if (k === 'class') el.className = v;
      else if (k === 'text') el.textContent = v;
      else if (k === 'on') for (const [ev, fn] of Object.entries(v)) el.addEventListener(ev, fn);
      else if (k === 'style') el.style.cssText = v;
      else if (k === 'icon') el.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[v]}</svg>`;
      else el.setAttribute(k, v === true ? '' : v);
    }
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

const fmtTime = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
/** Minutes, seconds and tenths, for the ranking where runs are close. */
const fmtTime1 = (s) => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, '0')}`;

export class UI {
  /**
   * @param {HTMLElement} root
   * @param {(key: string, vars?: Record<string, string|number>) => string} t
   * @param {object} host callbacks into the game
   */
  constructor(root, t, host) {
    this.root = root;
    this.t = t;
    this.host = host;
    this.last = {};
    this.ctl = {};
    this.toasts = [];
    this.selected = 0; // lesson index, or -1 for free drive
    this.modal = null;
    this.ui = h('div', { class: 'wd-ui' });
    root.append(this.ui);
    this.loading = h('div', { class: 'wd-veil' }, h('div', { class: 'wd-loading', role: 'status' }, h('div', { class: 'wd-spinner' }), h('div', { text: t('loading') }), h('small', { text: t('loading.engine') })));
    this.ui.append(this.loading);
  }

  /** Build everything that needs the engine's metadata. */
  build(meta, input) {
    this.meta = meta;
    this.input = input;
    this.buildHud();
    this.buildMenu();
    this.loading.remove();
    this.loading = null;
  }

  // ---------------------------------------------------------------------------------------
  // HUD

  button(id, icon, label, onPress, opts = {}) {
    const b = h('button', { type: 'button', class: `wd-btn ${opts.class || ''}`, 'aria-label': label, title: label, icon });
    if (opts.key) b.append(h('kbd', { text: opts.key, 'aria-hidden': 'true' }));
    if (opts.toggle) b.setAttribute('aria-pressed', 'false');
    this.press(b, onPress);
    if (id) this.ctl[id] = b;
    return b;
  }

  /**
   * Driving controls act on press, not release. A bare click still counts: that is all a
   * screen reader, voice control or a switch sends.
   */
  press(el, fn) {
    let handled = -1e9;
    const mark = () => (handled = performance.now());
    el.addEventListener('pointerdown', (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      mark();
      fn();
    });
    el.addEventListener('pointerup', mark);
    el.addEventListener('pointercancel', mark);
    el.addEventListener('keydown', (e) => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      // Keep Space from also reaching the brake.
      e.preventDefault();
      e.stopPropagation();
      mark();
      if (!e.repeat) fn();
    });
    el.addEventListener('keyup', (e) => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      e.preventDefault();
      mark();
    });
    el.addEventListener('click', () => {
      // Not the click that closes a press or key stroke already acted on.
      if (performance.now() - handled > 700) fn();
    });
  }

  buildHud() {
    const { t, host } = this;
    const cmd = (code, arg = 0) => () => host.command(code, arg);

    // --- Top row.
    this.stepNo = h('span', { class: 'wd-step-no' });
    this.stepName = h('span', { class: 'wd-step-name' });
    this.stepDist = h('span', { class: 'wd-step-dist' });
    this.stepText = h('p', { class: 'wd-step-text', 'aria-live': 'polite', 'aria-atomic': 'true' });
    this.stepBar = h('i');
    const step = h('div', { class: 'wd-glass wd-step wd-lesson-only' }, h('div', { class: 'wd-step-head' }, this.stepNo, this.stepName, this.stepDist), this.stepText, h('div', { class: 'wd-step-bar' }, this.stepBar));
    const freeBadge = h('div', { class: 'wd-glass wd-badge is-plain wd-free-only' }, h('span', { class: 'wd-free-label', text: t('hud.free') }));
    this.freeLabel = freeBadge.firstChild;

    this.scoreNum = h('b', { text: '100' });
    this.score = h('div', { class: 'wd-glass wd-score wd-lesson-only' }, h('span', { text: t('hud.score') }), this.scoreNum);
    this.demoBadge = h('div', { class: 'wd-glass wd-badge', hidden: true }, h('span', { text: t('hud.demo') }), h('button', { type: 'button', text: t('hud.demo.take'), on: { click: () => host.takeOver() } }));
    this.offroute = h('div', { class: 'wd-toast is-warn', hidden: true, text: t('event.offroute') });
    const mid = h('div', { class: 'wd-mid' }, this.score, this.demoBadge);

    this.map = h('canvas', { class: 'wd-map', role: 'img', 'aria-label': t('ctl.map') });
    const tools = h(
      'div',
      { class: 'wd-tools' },
      this.button('pause', 'pause', t('ctl.pause'), () => host.pause(), { key: 'Esc' }),
      this.button('camera', 'camera', t('ctl.camera'), cmd(CMD.CAMERA, -1), { key: 'C' }),
      this.button('reset', 'reset', t('ctl.reset'), cmd(CMD.RESET), { key: 'R', class: 'wd-free-only wd-drive-only' }),
    );
    const top = h('div', { class: 'wd-top' }, h('div', { class: 'wd-topleft' }, step, freeBadge), mid, h('div', { class: 'wd-topright' }, this.map, tools));

    this.toastBox = h('div', { class: 'wd-toasts', 'aria-live': 'assertive' }, this.offroute);

    // --- Bottom row: steering, dashboard, pedals.
    this.wheel = h('div', { class: 'wd-wheel', role: 'slider', 'aria-label': t('ctl.wheel'), 'aria-valuemin': '-100', 'aria-valuemax': '100', 'aria-valuenow': '0', tabindex: '-1' });
    this.wheel.innerHTML =
      '<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="42" fill="none" stroke="#e9eef3" stroke-width="9"/><circle cx="50" cy="50" r="42" fill="none" stroke="rgba(0,0,0,.35)" stroke-width="1" /><path d="M10 47h80v9H64l-6 10v24h-16V66l-6-10H10Z" fill="#dfe6ec"/><circle cx="50" cy="55" r="11" fill="#2b3440"/><rect x="46" y="3.500" width="8" height="10" rx="2" fill="#ff5f57"/></svg>';
    this.wheelSvg = this.wheel.firstChild;
    this.input.bindWheel(this.wheel);
    const bl = this.button('steerL', 'prev', t('ctl.left'), () => {});
    const br = this.button('steerR', 'next', t('ctl.right'), () => {});
    this.input.bindSteerButton(bl, -1);
    this.input.bindSteerButton(br, 1);
    this.steerBtns = h('div', { class: 'wd-steer-btns' }, bl, br);
    this.tiltDot = h('i');
    this.tilt = h('button', { type: 'button', class: 'wd-glass wd-tilt', title: t('set.calibrate'), 'aria-label': `${t('set.steer.tilt')}: ${t('set.calibrate')}`, on: { click: () => host.calibrate() } }, h('span', { text: t('set.steer.tilt') }), h('div', { class: 'wd-tilt-bar' }, this.tiltDot));
    const left = h(
      'div',
      { class: 'wd-side wd-drive-only' },
      this.button('sigL', 'left', t('ctl.signal_l'), cmd(CMD.SIGNAL, 1), { key: 'Z', class: 'wd-sig', toggle: true }),
      h('div', { class: 'wd-touch-only' }, this.wheel, this.steerBtns, this.tilt),
    );

    const switches = h(
      'div',
      { class: 'wd-switches' },
      this.button('hazard', 'hazard', t('ctl.hazard'), cmd(CMD.HAZARD), { key: 'H', class: 'is-red', toggle: true }),
      this.button('lights', 'lights', t('ctl.lights'), cmd(CMD.LIGHTS), { key: 'L', toggle: true }),
      this.button('beacon', 'beacon', t('ctl.beacon'), cmd(CMD.BEACON), { key: 'G', class: 'is-red wd-beacon', toggle: true }),
      this.button('horn', 'horn', t('ctl.horn'), cmd(CMD.HORN), { key: 'K' }),
      this.button('belt', 'belt', t('ctl.belt'), cmd(CMD.BELT), { key: 'B', toggle: true }),
      this.button('pbrake', 'pbrake', t('ctl.pbrake'), cmd(CMD.PBRAKE), { key: 'P', class: 'is-red', toggle: true }),
      this.button('engine', 'engine', t('ctl.engine'), cmd(CMD.ENGINE), { key: 'E', toggle: true }),
    );
    this.speedNum = h('b', { text: '0' });
    this.rpmBar = h('i');
    this.state = h('div', { class: 'wd-state', text: t('hud.off') });
    const gear = h('div', { class: 'wd-gear', role: 'group', 'aria-label': t('ctl.gear') });
    this.gears = ['P', 'R', 'N', 'D'].map((g, i) => {
      const b = h('button', { type: 'button', 'data-g': String(i), 'aria-label': `${t('ctl.gear')} ${g}`, 'aria-pressed': 'false' }, g, h('kbd', { text: String(i + 1), 'aria-hidden': 'true' }));
      this.press(b, () => host.command(CMD.GEAR, i));
      this.ctl[`gear${i}`] = b;
      gear.append(b);
      return b;
    });
    const cluster = h('div', { class: 'wd-glass wd-cluster' }, h('div', { class: 'wd-speed' }, this.speedNum, h('span', { text: 'km/h' })), h('div', { class: 'wd-meter' }, this.state, h('div', { class: 'wd-rpm' }, this.rpmBar)), gear);
    // With a mouse the view follows the mouse once the pointer is locked to the scene.
    this.lookHint = h('div', { class: 'wd-keys-hint wd-look-hint', text: t('hint.mouselook') });
    this.onLock = () => (this.lookHint.hidden = !!document.pointerLockElement);
    document.addEventListener('pointerlockchange', this.onLock);
    const dash = h('div', { class: 'wd-dash wd-drive-only' }, h('div', { class: 'wd-hints' }, (this.keysHint = h('div', { class: 'wd-keys-hint', text: '↑ ↓ ← →  /  W A S D' })), this.lookHint), switches, cluster);

    const brake = h('button', { type: 'button', class: 'wd-pedal is-brake', 'aria-label': t('ctl.brake') }, t('ctl.brake'));
    const accel = h('button', { type: 'button', class: 'wd-pedal is-accel', 'aria-label': t('ctl.accel') }, t('ctl.accel'));
    this.input.bindPedal(brake, 'brake');
    this.input.bindPedal(accel, 'accel');
    this.ctl.brake = brake;
    this.ctl.accel = accel;
    const up = this.button('liftUp', 'up', t('ctl.climb'), () => {}, { key: 'U' });
    const down = this.button('liftDown', 'down', t('ctl.descend'), () => {}, { key: 'J' });
    this.input.bindPedal(up, 'up');
    this.input.bindPedal(down, 'down');
    const lift = h('div', { class: 'wd-lift wd-air-only' }, up, down);
    this.exitBtn = h('button', { type: 'button', class: 'wd-pill is-ghost wd-free-only', icon: 'door', on: { click: cmd(CMD.EXIT) } });
    this.exitBtn.append(t('ctl.exit'));
    const right = h(
      'div',
      { class: 'wd-side is-right wd-drive-only' },
      this.exitBtn,
      lift,
      this.button('sigR', 'right', t('ctl.signal_r'), cmd(CMD.SIGNAL, -1), { key: 'X', class: 'wd-sig', toggle: true }),
      h('div', { class: 'wd-pedals wd-touch-only' }, brake, accel),
    );
    const bottom = h('div', { class: 'wd-bottom wd-drive-only' }, left, dash, right);

    // --- On foot.
    const knob = h('i');
    const stick = h('div', { class: 'wd-stick wd-touch-only', 'aria-label': t('hud.walk') }, knob);
    this.input.bindStick(stick, knob);
    this.enterBtn = h('button', { type: 'button', class: 'wd-pill', icon: 'door', on: { click: cmd(CMD.EXIT) } });
    this.enterBtn.append(t('ctl.enter'));
    const foot = h('div', { class: 'wd-foot wd-foot-only' }, h('div', null, stick), h('div', { class: 'wd-foot-actions' }, this.enterBtn));

    this.hud = h('div', { class: 'wd-hud' }, top, this.toastBox, bottom, foot);
    this.ui.append(this.hud);
    this.initMap();
  }

  setSteerMode(mode) {
    this.wheel.hidden = mode !== 'wheel';
    this.steerBtns.hidden = mode !== 'buttons';
    this.tilt.hidden = mode !== 'tilt';
  }

  // --- Minimap ---------------------------------------------------------------------------

  initMap() {
    const m = this.meta.map;
    const [x0, z0, x1, z1] = m.bounds;
    const W = 360;
    const H = 240;
    const pad = 8;
    const s = Math.min((W - pad * 2) / (x1 - x0), (H - pad * 2) / (z1 - z0));
    const ox = (W - (x1 - x0) * s) / 2 - x0 * s;
    const oz = (H - (z1 - z0) * s) / 2 - z0 * s;
    this.mapT = { s, ox, oz, W, H };
    this.map.width = W;
    this.map.height = H;
    const base = document.createElement('canvas');
    base.width = W;
    base.height = H;
    const c = base.getContext('2d');
    c.fillStyle = '#27402f';
    c.fillRect(0, 0, W, H);
    c.fillStyle = '#5d6672';
    for (const [cx, cz, hu, hw] of m.rects) c.fillRect(ox + (cx - hu) * s, oz + (cz - hw) * s, hu * 2 * s, hw * 2 * s);
    c.strokeStyle = '#5d6672';
    c.lineJoin = 'round';
    c.lineCap = 'butt';
    for (const r of m.roads) {
      c.lineWidth = Math.max(2, r.hw * 2 * s);
      c.beginPath();
      for (let i = 0; i < r.pts.length; i += 2) {
        const x = ox + r.pts[i] * s;
        const y = oz + r.pts[i + 1] * s;
        if (i === 0) c.moveTo(x, y);
        else c.lineTo(x, y);
      }
      if (r.closed) c.closePath();
      c.stroke();
    }
    c.fillStyle = '#c9d3dc';
    for (const [cx, cz, hx, hz] of m.buildings) c.fillRect(ox + (cx - hx) * s, oz + (cz - hz) * s, hx * 2 * s, hz * 2 * s);
    this.mapBase = base;
    this.mapRoute = null;
  }

  setRoute(route) {
    this.mapRoute = route && route.length ? route : null;
  }

  drawMap(hud) {
    const c = this.map.getContext('2d');
    const { s, ox, oz, W, H } = this.mapT;
    c.clearRect(0, 0, W, H);
    c.drawImage(this.mapBase, 0, 0);
    const r = this.mapRoute;
    if (r) {
      c.lineWidth = 3;
      c.lineJoin = 'round';
      c.strokeStyle = '#6fe0ff';
      c.beginPath();
      let pen = false;
      for (let i = 0; i < r.length; i += 2) {
        if (Number.isNaN(r[i])) {
          pen = false;
          continue;
        }
        const x = ox + r[i] * s;
        const y = oz + r[i + 1] * s;
        if (pen) c.lineTo(x, y);
        else c.moveTo(x, y);
        pen = true;
      }
      c.stroke();
    }
    // Position arrow (yaw 0 = north = up on the map, positive = left).
    const x = ox + hud[HUD.X] * s;
    const y = oz + hud[HUD.Z] * s;
    c.save();
    c.translate(x, y);
    c.rotate(-hud[HUD.YAW]);
    c.fillStyle = '#fff';
    c.strokeStyle = '#0c1218';
    c.lineWidth = 2;
    c.beginPath();
    c.moveTo(0, -10);
    c.lineTo(7, 8);
    c.lineTo(0, 4);
    c.lineTo(-7, 8);
    c.closePath();
    c.fill();
    c.stroke();
    c.restore();
  }

  // --- Per-frame update --------------------------------------------------------------------

  set(key, value, apply) {
    if (this.last[key] === value) return;
    this.last[key] = value;
    apply(value);
  }

  toast(text, kind = '', points = 0, ms = 3200) {
    const el = h('div', { class: `wd-toast ${kind}` }, h('span', { text }), points ? h('b', { text: String(points) }) : null);
    this.toastBox.append(el);
    while (this.toastBox.children.length > 4) this.toastBox.children[1].remove();
    setTimeout(() => {
      el.classList.add('is-out');
      setTimeout(() => el.remove(), 320);
    }, ms);
  }

  /** @param {Float32Array} hud */
  update(hud, frame) {
    const t = this.t;
    const mode = hud[HUD.MODE];
    const onFoot = hud[HUD.ON_FOOT] > 0.5;
    const lesson = mode === MODE.LESSON || mode === MODE.RESULT;
    const view = mode === MODE.MENU ? 'menu' : onFoot ? 'foot' : mode === MODE.RESULT ? 'result' : 'drive';
    this.set('view', view, (v) => (this.root.dataset.mode = v));
    if (this.focusWant === view && !this.modal) {
      this.focusWant = null;
      this.startBtn.focus({ preventScroll: true });
    }
    this.set('lesson', lesson ? '1' : '0', (v) => (this.root.dataset.lesson = v));
    if (mode === MODE.MENU) return;

    const pressed = (id, v) => this.ctl[id].setAttribute('aria-pressed', String(v));
    const on = (id, flag) =>
      this.set(`on:${id}`, flag, (v) => {
        this.ctl[id].classList.toggle('is-on', v);
        if (this.ctl[id].hasAttribute('aria-pressed')) pressed(id, v);
      });
    const blink = hud[HUD.BLINK] > 0.5;
    const sig = hud[HUD.SIGNAL];
    const hazard = hud[HUD.HAZARD] > 0.5;
    this.set('sigL', (sig > 0 || hazard) && blink, (v) => this.ctl.sigL.classList.toggle('is-blink', v));
    this.set('sigR', (sig < 0 || hazard) && blink, (v) => this.ctl.sigR.classList.toggle('is-blink', v));
    this.set('sigLon', sig > 0, (v) => pressed('sigL', v));
    this.set('sigRon', sig < 0, (v) => pressed('sigR', v));
    on('hazard', hazard);
    on('lights', hud[HUD.LIGHTS] > 0.5);
    on('belt', hud[HUD.BELT] > 0.5);
    on('pbrake', hud[HUD.PBRAKE] > 0.5);
    on('engine', hud[HUD.ENGINE] > 0.5);
    on('horn', hud[HUD.HORN] > 0.5);
    on('beacon', hud[HUD.BEACON] > 0.5);
    this.set('canBeacon', hud[HUD.CAN_BEACON] > 0.5, (v) => (this.ctl.beacon.hidden = !v));
    const air = hud[HUD.AIR] > 0.5;
    this.set('air', air, (v) => (this.root.dataset.air = v ? '1' : '0'));
    const gear = hud[HUD.GEAR];
    this.set('gear', gear, (g) =>
      this.gears.forEach((b, i) => {
        b.classList.toggle('is-on', i === g);
        b.setAttribute('aria-pressed', i === g ? 'true' : 'false');
      }),
    );
    this.set('speed', Math.round(hud[HUD.SPEED]), (v) => (this.speedNum.textContent = String(v)));
    // The keyboard reminder has done its job once the car moves.
    if (!this.keysHint.hidden && hud[HUD.SPEED] > 3) this.keysHint.hidden = true;
    const engineOn = hud[HUD.ENGINE] > 0.5;
    // A helicopter shows its height above the ground in place of the drive state.
    const state = air ? `alt:${Math.round(hud[HUD.ALT])}` : !engineOn ? 'off' : hud[HUD.EV_MODE] > 0.5 ? 'ev' : 'ready';
    this.set('state', state, (v) => {
      this.state.textContent = air ? t('hud.alt', { n: v.slice(4) }) : t(`hud.${v}`);
      this.state.classList.toggle('is-on', air ? engineOn : v !== 'off');
    });
    if (frame % 2 === 0) {
      const rpm = engineOn && state !== 'ev' ? Math.min(1, hud[HUD.RPM] / Math.max(1, hud[HUD.MAX_RPM])) : 0;
      this.set('rpm', Math.round(rpm * 50), (v) => (this.rpmBar.style.width = `${v * 2}%`));
    }

    // Steering display.
    const wv = this.input.wheelVisual;
    const ang = wv === null ? hud[HUD.STEER] * -1 * WHEEL_LOCK : wv * WHEEL_LOCK;
    this.set('wheel', Math.round(ang * 60), (v) => (this.wheelSvg.style.transform = `rotate(${v / 60}rad)`));
    this.set('wheelNow', Math.round((ang / WHEEL_LOCK) * 20) * 5, (v) => this.wheel.setAttribute('aria-valuenow', String(v)));
    if (!this.tilt.hidden) this.set('tilt', Math.round(this.input.tilt.value * 50), (v) => (this.tiltDot.style.left = `${50 + v}%`));

    // Free drive extras.
    this.set('canExit', hud[HUD.CAN_EXIT] > 0.5, (v) => (this.exitBtn.disabled = !v));
    const canEnter = hud[HUD.CAN_ENTER];
    this.set('canEnter', canEnter, (v) => {
      this.enterBtn.hidden = v < 0.5;
      if (v >= 0.5) {
        const veh = this.meta.vehicles[Math.round(v) - 1];
        this.enterBtn.lastChild.textContent = veh ? `${t('ctl.enter')} · ${t(`veh.${veh.key}`)}` : t('ctl.enter');
      }
    });
    this.set('freeLabel', onFoot, (v) => (this.freeLabel.textContent = t(v ? 'hud.walk' : 'hud.free')));

    // Lesson progress.
    if (lesson) {
      const demo = hud[HUD.DEMO] > 0.5;
      this.set('demo', demo, (v) => (this.demoBadge.hidden = !v));
      const steps = hud[HUD.STEPS];
      const stepIdx = Math.min(hud[HUD.STEP], steps - 1);
      const l = this.meta.lessons[hud[HUD.LESSON]];
      const veh = this.meta.vehicles[hud[HUD.VEHICLE]];
      const keys = stepsFor(this.meta, hud[HUD.VEHICLE], hud[HUD.LESSON]);
      const key = keys ? keys[stepIdx] : '';
      this.set('step', `${hud[HUD.LESSON]}:${stepIdx}:${steps}:${key}`, () => {
        this.stepNo.textContent = `${stepIdx + 1}/${steps}`;
        this.stepName.textContent = l ? t(`lesson.${l.key}`) : '';
        this.stepText.textContent = key ? t(`step.${key}`) : '';
        this.stepBar.style.width = `${(stepIdx / Math.max(1, steps)) * 100}%`;
        this.stepKey = key;
      });
      const dist = hud[HUD.DIST];
      // Negative: the stop box has been passed by that many metres.
      const over = dist < -0.4;
      this.set('dist', over ? -2 : dist > 0.5 && dist < 9000 ? Math.round(dist) : -1, (v) => {
        this.stepDist.textContent = v === -2 ? t('hud.over') : v < 0 ? '' : t('hud.dist', { n: v });
        this.stepDist.classList.toggle('is-over', v === -2);
      });
      this.set('score', hud[HUD.SCORE], (v) => {
        this.scoreNum.textContent = String(v);
        this.score.classList.toggle('is-low', v < this.meta.pass);
      });
      this.set('offroute', hud[HUD.OFFROUTE] > 0.5 && !demo, (v) => (this.offroute.hidden = !v));
      // Which control to press next.
      let hint = demo ? '' : STEP_HINTS[this.stepKey] || '';
      if (!demo && !hint) {
        if (this.stepKey === 'park') hint = gear !== 0 ? 'gear0' : 'pbrake';
        else if (this.stepKey === 'turn_back' || this.stepKey === 'para_back') hint = gear !== 1 ? 'gear1' : '';
        else if (this.stepKey === 'turn_out' || this.stepKey === 'para_out') hint = gear !== 3 ? 'gear3' : '';
      }
      this.set('hint', hint, (v) => {
        if (this.hintEl) this.hintEl.classList.remove('is-hint');
        this.hintEl = v ? this.ctl[v] : null;
        if (this.hintEl) this.hintEl.classList.add('is-hint');
      });
      // New penalty.
      const ev = hud[HUD.EVENT];
      const age = hud[HUD.EVENT_AGE];
      if (ev > 0 && (ev !== this.lastEv || age < this.lastEvAge - 0.001) && age < 1) {
        const e = this.meta.events[ev];
        if (e && e.key !== 'offroute') {
          this.toast(t(`event.${e.key}`), 'is-bad', e.points);
          this.host.cue('penalty');
        }
      }
      this.lastEv = ev;
      this.lastEvAge = age;
    } else {
      this.set('demo', false, () => (this.demoBadge.hidden = true));
      this.set('offroute', false, () => (this.offroute.hidden = true));
      this.set('hint', '', () => {
        if (this.hintEl) this.hintEl.classList.remove('is-hint');
        this.hintEl = null;
      });
    }

    // Refused operation ("press the brake first").
    const notice = hud[HUD.NOTICE];
    const nAge = hud[HUD.NOTICE_AGE];
    if (notice > 0 && nAge < 0.5 && (this.lastNotice !== notice || nAge < this.lastNoticeAge - 0.001)) {
      const k = this.meta.notices[notice];
      if (k) {
        this.toast(t(`notice.${k}`), 'is-warn', 0, 2400);
        this.host.cue('notice');
      }
    }
    this.lastNotice = notice;
    this.lastNoticeAge = nAge;

    if (frame % 3 === 0) this.drawMap(hud);
  }

  // ---------------------------------------------------------------------------------------
  // Menu

  buildMenu() {
    const { t, host, meta } = this;
    this.userChip = h('div', { class: 'wd-glass wd-user', hidden: true });
    const head = h(
      'div',
      { class: 'wd-menu-head' },
      h('div', { class: 'wd-logo' }, (() => {
        const s = h('span');
        s.innerHTML = LEAF;
        return s.firstChild;
      })(), host.appName),
      this.userChip,
      this.menuButton('trophy', t('rank.title'), () => this.openRanking()),
      this.menuButton('settings', t('menu.settings'), () => this.openSettings()),
      this.menuButton('close', t('menu.exit'), () => host.exit()),
    );

    this.list = h('div', { class: 'wd-list', role: 'group', 'aria-label': t('menu.lessons') });
    this.items = meta.lessons.map((l, i) => {
      const tag = h('span', { class: 'wd-tag' });
      const sub = h('div', { class: 'wd-item-sub' });
      const b = h('button', { type: 'button', class: 'wd-item', 'aria-pressed': 'false', on: { click: () => this.select(i) } }, h('span', { class: 'wd-item-no', text: String(i + 1) }), h('span', null, h('div', { class: 'wd-item-name', text: t(`lesson.${l.key}`) }), sub), tag);
      this.list.append(b);
      return { b, tag, sub, l };
    });
    this.freeItem = h('button', { type: 'button', class: 'wd-item', 'aria-pressed': 'false', on: { click: () => this.select(-1) } }, h('span', { class: 'wd-item-no', icon: 'walk' }), h('span', null, h('div', { class: 'wd-item-name', text: t('menu.free') })), h('span'));
    this.list.append(this.freeItem);
    const panel = h('div', { class: 'wd-glass wd-panel' }, h('h2', { text: t('menu.lessons') }), this.list);

    this.dTitle = h('h3', { id: 'wd-d-title' });
    this.dDesc = h('p', { id: 'wd-d-desc' });
    this.dNote = h('p', { class: 'wd-note', id: 'wd-d-note', hidden: true, text: t('menu.unavailable') });
    this.vName = h('div', { class: 'wd-veh-name' });
    this.vDesc = h('div', { class: 'wd-veh-desc' });
    this.vSpecs = h('ul', { class: 'wd-specs' });
    const veh = h('div', { class: 'wd-veh' }, this.menuButton('prev', t('menu.prev'), () => host.selectVehicle(-1)), h('div', { 'aria-live': 'polite', 'aria-atomic': 'true' }, this.vName, this.vDesc, this.vSpecs), this.menuButton('next', t('menu.next'), () => host.selectVehicle(1)));
    this.swatches = h('div', { class: 'wd-swatches', role: 'group', 'aria-label': t('menu.color') });
    this.swatchEls = PAINTS.map((p, i) => {
      const b = h('button', { type: 'button', class: 'wd-swatch', 'aria-label': t(`color.${i}`), title: t(`color.${i}`), 'aria-pressed': 'false', on: { click: () => host.setPaint(i) } }, h('i', { style: `background:${p[3]}` }));
      this.swatches.append(b);
      return b;
    });
    const about = 'wd-d-title wd-d-desc wd-d-note';
    this.demoBtn = h('button', { type: 'button', class: 'wd-pill is-ghost', text: t('menu.demo'), 'aria-describedby': about, on: { click: () => host.start(this.selected, true) } });
    this.startBtn = h('button', { type: 'button', class: 'wd-pill', text: t('menu.start'), 'aria-describedby': about, on: { click: () => host.start(this.selected, false) } });
    const detail = h('div', { class: 'wd-glass wd-panel wd-detail' }, this.dTitle, this.dDesc, this.dNote, veh, this.swatches, h('div', { class: 'wd-actions' }, this.demoBtn, this.startBtn));
    this.menu = h('div', { class: 'wd-menu' }, head, panel, h('div', { class: 'wd-right' }, detail));
    this.ui.append(this.menu);
  }

  menuButton(icon, label, fn) {
    return h('button', { type: 'button', class: 'wd-btn', 'aria-label': label, title: label, icon, on: { click: fn } });
  }

  select(i) {
    this.selected = i;
    this.refreshMenu();
  }

  /** @param {{vehicle:number, paint:number, best:(key:string, large:boolean)=>any, user:any}} s */
  setMenuState(s) {
    this.menuState = s;
    this.refreshMenu();
  }

  refreshMenu() {
    const { t, meta } = this;
    const s = this.menuState;
    if (!s) return;
    const v = meta.vehicles[s.vehicle];
    this.items.forEach(({ b, tag, sub, l }, i) => {
      const keys = stepsFor(meta, s.vehicle, i);
      const best = s.best(l.key, v.large);
      b.setAttribute('aria-pressed', this.selected === i ? 'true' : 'false');
      b.classList.toggle('is-off', !keys);
      sub.textContent = keys ? t('menu.steps', { n: keys.length }) : t(v.large && !l.large ? 'menu.cars_only' : 'menu.na');
      tag.hidden = !best;
      if (best) {
        tag.textContent = best.passed ? `${t('menu.passed')} ${best.best}` : t('menu.best', { n: best.best });
        tag.classList.toggle('is-pass', !!best.passed);
      }
    });
    this.freeItem.setAttribute('aria-pressed', this.selected < 0 ? 'true' : 'false');
    const l = this.selected >= 0 ? meta.lessons[this.selected] : null;
    const ok = !l || !!stepsFor(meta, s.vehicle, this.selected);
    this.dTitle.textContent = l ? `${this.selected + 1}. ${t(`lesson.${l.key}`)}` : t('menu.free');
    this.dDesc.textContent = l ? t(`lesson.${l.key}.desc`) : t('menu.free.desc');
    this.dNote.hidden = ok;
    this.demoBtn.hidden = !l;
    this.demoBtn.disabled = !ok;
    this.startBtn.disabled = !ok;
    this.startBtn.textContent = l ? t('menu.start') : t('menu.free');
    this.vName.textContent = t(`veh.${v.key}`);
    this.vDesc.textContent = t(`veh.${v.key}.desc`);
    const num = (n, d) => n.toLocaleString(this.root.lang || undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
    this.vSpecs.replaceChildren(
      h('li', null, `${t('spec.len')} `, h('b', { text: `${num(v.len, 2)} m` })),
      h('li', null, `${t('spec.width')} `, h('b', { text: `${num(v.width, 2)} m` })),
      h('li', null, `${t('spec.turn')} `, h('b', { text: `${num(v.turn, 1)} m` })),
      h('li', null, `${t('spec.mass')} `, h('b', { text: `${num(v.mass, 0)} kg` })),
    );
    this.swatches.hidden = v.paintable === false;
    this.swatchEls.forEach((b, i) => b.setAttribute('aria-pressed', i === s.paint ? 'true' : 'false'));
    const u = s.user;
    this.userChip.hidden = !u;
    if (u) {
      const kids = [];
      if (u.picture) kids.push(h('img', { src: u.picture, alt: '', width: '28', height: '28', referrerpolicy: 'no-referrer' }));
      kids.push(h('span', { text: u.name }));
      this.userChip.replaceChildren(...kids);
    }
  }

  paint(i) {
    return PAINTS[i] || PAINTS[0];
  }

  // ---------------------------------------------------------------------------------------
  // Dialogs

  openModal(content, opts = {}) {
    this.closeModal();
    const box = h('div', { class: `wd-glass wd-modal ${opts.wide ? 'is-wide' : ''}`, role: 'dialog', 'aria-modal': 'true', 'aria-label': opts.label || '', 'aria-describedby': opts.describedBy || null }, content);
    const veil = h('div', { class: 'wd-veil' }, box);
    this.modal = { veil, onClose: opts.onClose, restore: document.activeElement, sticky: !!opts.sticky };
    for (const el of this.behind()) el.inert = true;
    veil.addEventListener('pointerdown', (e) => {
      if (e.target === veil && !opts.sticky) this.closeModal(true);
    });
    veil.addEventListener('keydown', (e) => {
      if (e.key !== 'Tab') return;
      const f = [...box.querySelectorAll('button:not([disabled]):not([hidden]), input, select')].filter((el) => el.offsetParent !== null);
      if (!f.length) return;
      const first = f[0];
      const lastEl = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        lastEl.focus();
      } else if (!e.shiftKey && document.activeElement === lastEl) {
        e.preventDefault();
        first.focus();
      }
    });
    this.ui.append(veil);
    const focus = box.querySelector('[data-autofocus]') || box.querySelector('button');
    if (focus) focus.focus({ preventScroll: true });
    return box;
  }

  /** @returns {boolean} true when a dialog was open */
  closeModal(notify = false) {
    const m = this.modal;
    if (!m) return false;
    this.modal = null;
    m.veil.remove();
    for (const el of this.behind()) el.inert = false;
    // Back to where the player was, unless that control has gone with the screen it was on.
    if (m.restore && m.restore.isConnected && typeof m.restore.focus === 'function' && m.restore.getClientRects().length) m.restore.focus({ preventScroll: true });
    if (notify && m.onClose) m.onClose();
    return true;
  }

  /** Everything a dialog covers. */
  behind() {
    return [...this.ui.children].filter((el) => !el.classList.contains('wd-veil'));
  }

  /** Put the keyboard on the screen that has just appeared. */
  focusView(menu) {
    // Driving: the game itself, so that Space stays the brake and not a button's key.
    // The menu only appears with the next frame, so its button is focused then.
    this.focusWant = menu ? 'menu' : null;
    if (!menu && !this.modal) this.root.focus({ preventScroll: true });
  }

  get modalOpen() {
    return !!this.modal;
  }

  get modalSticky() {
    return !!(this.modal && this.modal.sticky);
  }

  pill(text, fn, ghost = false, auto = false) {
    return h('button', { type: 'button', class: `wd-pill ${ghost ? 'is-ghost' : ''}`, text, 'data-autofocus': auto || null, on: { click: fn } });
  }

  openPause(inLesson) {
    const { t, host } = this;
    this.openModal(
      h(
        'div',
        { class: 'wd-stack' },
        h('h2', { text: t('pause.title') }),
        this.pill(t('pause.resume'), () => host.resume(), false, true),
        inLesson ? this.pill(t('pause.restart'), () => host.restart(), true) : null,
        this.pill(t('menu.settings'), () => this.openSettings(() => this.openPause(inLesson)), true),
        this.pill(t('pause.menu'), () => host.toMenu(), true),
      ),
      { label: t('pause.title'), onClose: () => host.resume() },
    );
  }

  openSettings(back) {
    const { t, host } = this;
    const s = host.settings();
    const seg = (key, options, current) => {
      const box = h('div', { class: 'wd-seg', role: 'group', 'aria-label': t(`set.${key === 'env' ? 'time' : key}`) });
      const btns = options.map(([value, label]) => {
        const b = h('button', { type: 'button', text: label, 'aria-pressed': String(value === current), on: { click: () => {
          btns.forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
          host.setSetting(key, value);
        } } });
        box.append(b);
        return b;
      });
      return box;
    };
    const range = (key, min, max, step, value, label) => h('input', { type: 'range', min, max, step, value, 'aria-label': label, on: { input: (e) => host.setSetting(key, Number(e.target.value)) } });
    const steerCurrent = host.steerMode();
    const done = () => {
      this.closeModal();
      if (back) back();
      else host.settingsClosed();
    };
    this.openModal(
      h(
        'div',
        null,
        h('h2', { text: t('set.title') }),
        h('div', { class: 'wd-field wd-touch-only' }, h('span', { text: t('set.steer') }), seg('steer', [['tilt', t('set.steer.tilt')], ['wheel', t('set.steer.wheel')], ['buttons', t('set.steer.buttons')]], steerCurrent)),
        h('div', { class: 'wd-field wd-touch-only' }, h('span', { text: t('set.sens') }), h('div', null, range('sens', '0.5', '2', '0.1', String(s.sens), t('set.sens')), h('button', { type: 'button', class: 'wd-pill is-ghost', style: 'min-height:36px;font-size:12px', text: t('set.calibrate'), on: { click: () => host.calibrate() } }))),
        h('div', { class: 'wd-field' }, h('span', { text: t('set.time') }), seg('env', [0, 1, 2, 3].map((i) => [i, t(`set.time.${i}`)]), s.env)),
        h('div', { class: 'wd-field' }, h('span', { text: t('set.quality') }), seg('quality', [0, 1, 2].map((i) => [i, t(`set.quality.${i}`)]), s.quality)),
        h('div', { class: 'wd-field' }, h('span', { text: t('set.sound') }), range('volume', '0', '1', '0.05', String(s.volume), t('set.sound'))),
        h('div', { class: 'wd-keys', role: 'document', tabindex: '0', 'aria-label': t('set.keys') }, h('p', { text: t('keys.drive') }), h('p', { text: t('keys.car') }), h('p', { text: t('keys.sig') }), h('p', { text: t('keys.misc') })),
        h('div', { style: 'margin-top:12px' }, this.pill(t('set.done'), done, false, true)),
      ),
      { label: t('set.title'), wide: true, onClose: () => (back ? back() : host.settingsClosed()) },
    );
  }

  /** @param {{demo:boolean, passed:boolean, failed:boolean, score:number, time:number, log:Array<[number,number]>, best:boolean, hasNext:boolean, failEv:number}} r */
  showResult(r) {
    const { t, host, meta } = this;
    if (r.demo) {
      this.openModal(h('div', { class: 'wd-stack' }, h('h2', { text: t('result.demo') }), this.pill(t('result.try'), () => host.restart(false), false, true), this.pill(t('result.menu'), () => host.toMenu(), true)), { label: t('result.demo'), sticky: true });
      return;
    }
    const stamp = h('div', { id: 'wd-r-stamp', class: `wd-stamp ${r.passed ? '' : 'is-fail'}`, text: r.passed ? t('result.pass') : r.failed ? t('result.stopped') : t('result.fail') });
    const nums = h('div', { id: 'wd-r-nums', class: 'wd-result-nums' }, h('div', null, t('result.score'), h('b', { text: String(r.score) })), h('div', null, t('result.time'), h('b', { text: fmtTime(r.time) })));
    const items = r.log.map(([ev, pts]) => {
      const e = meta.events[ev];
      return h('li', null, h('span', { text: e ? t(`event.${e.key}`) : '' }), h('b', { text: pts ? String(pts) : '×' }));
    });
    const log = items.length ? h('ul', { id: 'wd-r-log', class: 'wd-log', 'aria-label': t('result.deductions') }, items) : h('p', { id: 'wd-r-log', style: 'margin:12px 0;color:var(--dim)', text: t('result.none') });
    this.openModal(
      h(
        'div',
        null,
        h('div', { class: 'wd-result-head' }, stamp, nums),
        r.best ? h('p', { style: 'margin:8px 0 0;color:var(--accent);font-weight:800', text: t('result.best') }) : null,
        log,
        r.ranked ? this.rankBox(r) : null,
        h('div', { class: 'wd-row' }, this.pill(t('result.menu'), () => host.toMenu(), true), this.pill(t('result.retry'), () => host.restart(), !r.passed ? false : true, !r.passed), r.passed && r.hasNext ? this.pill(t('result.next'), () => host.next(), false, true) : null),
      ),
      { label: r.passed ? t('result.pass') : r.failed ? t('result.stopped') : t('result.fail'), describedBy: 'wd-r-nums wd-r-log', wide: true, sticky: true },
    );
  }

  // ---------------------------------------------------------------------------------------
  // Ranking

  /**
   * Boards of every lesson, by vehicle class.
   * @param {{ lesson?: number, large?: boolean, back?: () => void }} opts `back` reopens the
   *   screen this was opened from.
   */
  openRanking(opts = {}) {
    const { t, meta } = this;
    const s = this.menuState;
    let li = opts.lesson ?? (this.selected >= 0 ? this.selected : 0);
    let large = opts.large ?? !!(s && meta.vehicles[s.vehicle]?.large);
    const body = h('div', { class: 'wd-rank-body', 'aria-live': 'polite' });
    let seq = 0;
    const load = async () => {
      const my = ++seq;
      body.replaceChildren(h('p', { class: 'wd-rank-msg', text: t('rank.loading') }));
      try {
        const r = await ranking.top(ranking.boardOf(meta.lessons[li].key, large));
        if (my === seq) body.replaceChildren(this.rankTable(r));
      } catch {
        if (my === seq) body.replaceChildren(h('p', { class: 'wd-rank-msg', text: t('rank.error') }));
      }
    };
    const select = h(
      'select',
      { class: 'wd-select', 'aria-label': t('rank.lesson'), on: { change: (e) => ((li = Number(e.target.value)), load()) } },
      meta.lessons.map((l, i) => h('option', { value: String(i), selected: i === li }, `${i + 1}. ${t(`lesson.${l.key}`)}`)),
    );
    const cls = h('div', { class: 'wd-seg', role: 'group', 'aria-label': t('rank.class') });
    const clsBtns = [
      [false, t('rank.car')],
      [true, t('rank.large')],
    ].map(([v, label]) => {
      const b = h('button', { type: 'button', text: label, 'aria-pressed': String(v === large), on: { click: () => {
        large = v;
        clsBtns.forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
        load();
      } } });
      cls.append(b);
      return b;
    });
    const name = ranking.rankName();
    const foot = h('p', { class: 'wd-rank-foot' });
    if (name) {
      foot.append(t('rank.as', { name }), ' ', h('button', { type: 'button', class: 'wd-link', text: t('rank.leave'), on: { click: () => {
        ranking.leaveRanking();
        foot.replaceChildren(t('rank.left'));
      } } }));
    } else foot.textContent = t('rank.how');
    const close = () => {
      this.closeModal();
      if (opts.back) opts.back();
    };
    this.openModal(
      h('div', null, h('h2', { text: t('rank.title') }), h('div', { class: 'wd-rank-pick' }, select, cls), body, foot, h('div', { style: 'margin-top:12px' }, this.pill(t('rank.close'), close, false, true))),
      { label: t('rank.title'), wide: true, onClose: opts.back },
    );
    load();
  }

  rankTable(r) {
    const { t } = this;
    if (!r.entries.length) return h('p', { class: 'wd-rank-msg', text: t('rank.empty') });
    const rows = r.entries.map((e) =>
      h('tr', { class: r.me && r.me.rank === e.rank ? 'is-me' : null }, h('td', { text: String(e.rank) }), h('td', { class: 'wd-rank-name', text: e.name }), h('td', { text: String(e.score) }), h('td', { text: fmtTime1(e.time) })),
    );
    const head = h('tr', null, h('th', { text: t('rank.rank') }), h('th', { text: t('rank.name') }), h('th', { text: t('result.score') }), h('th', { text: t('result.time') }));
    return h(
      'div',
      null,
      h('div', { class: 'wd-rank-scroll' }, h('table', { class: 'wd-rank-table' }, h('thead', null, head), h('tbody', null, rows))),
      h('p', { class: 'wd-rank-msg', text: r.me ? t('rank.you', { rank: r.me.rank, total: r.total }) : t('rank.total', { total: r.total }) }),
    );
  }

  /**
   * The ranking part of a passing result: a name to enter it under the first time, then the
   * place it earned. What happened is kept on `r.ranked`, so reopening the result after
   * looking at the boards does not send the run again.
   */
  rankBox(r) {
    const { t } = this;
    const rk = r.ranked;
    const box = h('div', { class: 'wd-rank-box', 'aria-live': 'polite' });
    const view = h('button', { type: 'button', class: 'wd-link', text: t('rank.view'), on: { click: () => this.openRanking({ lesson: rk.lesson, large: rk.large, back: () => this.showResult(r) }) } });
    const show = () => {
      const d = rk.done;
      box.replaceChildren(h('p', { class: 'wd-rank-msg' }, h('b', { text: t('rank.place', { rank: d.rank, total: d.total }) }), d.best ? null : ` ${t('rank.kept')}`), view);
    };
    const form = (failed) => {
      const msg = h('p', { class: 'wd-rank-msg', text: failed ? t('rank.error') : t('rank.join') });
      const input = h('input', { type: 'text', class: 'wd-input', maxlength: '24', autocomplete: 'nickname', enterkeyhint: 'send', placeholder: t('rank.name.ph'), 'aria-label': t('rank.name'), value: rk.name || ranking.rankName() });
      const go = () => {
        const n = ranking.cleanName(input.value);
        if (!n) {
          msg.textContent = t('rank.name.bad');
          input.focus();
          return;
        }
        send(n);
      };
      input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          go();
        }
      });
      box.replaceChildren(msg, h('div', { class: 'wd-rank-form' }, input, h('button', { type: 'button', class: 'wd-pill', text: failed ? t('rank.retry') : t('rank.send'), on: { click: go } })), view);
    };
    const send = async (name) => {
      rk.name = name;
      rk.sending = true;
      box.replaceChildren(h('p', { class: 'wd-rank-msg', text: t('rank.sending') }));
      try {
        rk.done = await ranking.submit(rk.board, name, rk.score, rk.time);
        ranking.setRankName(name);
        rk.failed = false;
      } catch {
        rk.failed = true;
      }
      rk.sending = false;
      if (!box.isConnected) return;
      if (rk.done) show();
      else form(true);
    };
    if (rk.done) show();
    else if (rk.sending) box.replaceChildren(h('p', { class: 'wd-rank-msg', text: t('rank.sending') }));
    else if (!rk.failed && !rk.name && ranking.rankName()) send(ranking.rankName());
    else form(rk.failed);
    return box;
  }

  showError(message, canReload) {
    const { t, host } = this;
    if (this.loading) {
      this.loading.remove();
      this.loading = null;
    }
    this.openModal(h('div', { class: 'wd-stack' }, h('p', { style: 'margin:0 0 6px;font-size:15px;line-height:1.6;user-select:text', text: message }), canReload ? this.pill(t('err.reload'), () => location.reload(), false, true) : null, this.pill(t('err.close'), () => host.exit(), true, !canReload)), { label: message, sticky: true });
  }

  destroy() {
    document.removeEventListener('pointerlockchange', this.onLock);
    this.ui.remove();
  }
}
