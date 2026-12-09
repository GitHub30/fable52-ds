// Procedural sound with the Web Audio API: engine, tyres, indicator relay, horn and cues.
// No audio files are downloaded.

import { HUD } from './engine.js';

export class Sound {
  constructor() {
    this.ctx = null;
    this.volume = 0.7;
    this.prev = { blink: 0, hit: 0, horn: 0 };
    this.large = false;
  }

  /** Must be called from a user gesture. */
  start() {
    if (this.ctx) {
      if (this.ctx.state === 'suspended') this.ctx.resume().catch(() => {});
      return;
    }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    let ctx;
    try {
      ctx = new AC({ latencyHint: 'interactive' });
    } catch {
      return;
    }
    this.ctx = ctx;
    const master = ctx.createGain();
    master.gain.value = this.volume;
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -14;
    comp.ratio.value = 6;
    master.connect(comp).connect(ctx.destination);
    this.master = master;

    // Shared noise buffer.
    const len = ctx.sampleRate * 2;
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const d = buf.getChannelData(0);
    let last = 0;
    for (let i = 0; i < len; i++) {
      const w = Math.random() * 2 - 1;
      last = (last + 0.04 * w) / 1.04;
      d[i] = last * 4.2 + w * 0.12;
    }
    this.noise = buf;
    const noiseSrc = (filterType, freq, q) => {
      const s = ctx.createBufferSource();
      s.buffer = buf;
      s.loop = true;
      const f = ctx.createBiquadFilter();
      f.type = filterType;
      f.frequency.value = freq;
      f.Q.value = q;
      const g = ctx.createGain();
      g.gain.value = 0;
      s.connect(f).connect(g).connect(master);
      s.start();
      return { f, g };
    };

    // Engine: two detuned oscillators through a low-pass that opens with load.
    const eg = ctx.createGain();
    eg.gain.value = 0;
    const ef = ctx.createBiquadFilter();
    ef.type = 'lowpass';
    ef.frequency.value = 300;
    ef.Q.value = 1.2;
    const o1 = ctx.createOscillator();
    o1.type = 'sawtooth';
    const o2 = ctx.createOscillator();
    o2.type = 'square';
    const g2 = ctx.createGain();
    g2.gain.value = 0.45;
    o1.connect(ef);
    o2.connect(g2).connect(ef);
    ef.connect(eg).connect(master);
    o1.start();
    o2.start();
    this.engine = { o1, o2, f: ef, g: eg };
    this.rumble = noiseSrc('lowpass', 160, 0.7);

    // Electric drive whine.
    const wo = ctx.createOscillator();
    wo.type = 'sine';
    const wg = ctx.createGain();
    wg.gain.value = 0;
    wo.connect(wg).connect(master);
    wo.start();
    this.whine = { o: wo, g: wg };

    this.road = noiseSrc('bandpass', 420, 0.6);
    this.skid = noiseSrc('bandpass', 1900, 3.5);

    // Horn.
    const hg = ctx.createGain();
    hg.gain.value = 0;
    for (const f of [415, 524]) {
      const o = ctx.createOscillator();
      o.type = 'square';
      o.frequency.value = f;
      const lp = ctx.createBiquadFilter();
      lp.type = 'lowpass';
      lp.frequency.value = 2400;
      o.connect(lp).connect(hg);
      o.start();
    }
    hg.connect(master);
    this.horn = hg;

    // Siren: one oscillator whose pitch is stepped or swept from update().
    const so = ctx.createOscillator();
    so.type = 'square';
    const sf = ctx.createBiquadFilter();
    sf.type = 'bandpass';
    sf.frequency.value = 1100;
    sf.Q.value = 0.9;
    const sg = ctx.createGain();
    sg.gain.value = 0;
    so.connect(sf).connect(sg).connect(master);
    so.start();
    this.siren = { o: so, g: sg };

    // Rotor: low noise chopped at the rate the blades pass, and a turbine whine.
    const rn = noiseSrc('lowpass', 240, 0.8);
    const chop = ctx.createOscillator();
    chop.type = 'sine';
    const depth = ctx.createGain();
    depth.gain.value = 0;
    chop.connect(depth).connect(rn.g.gain);
    chop.start();
    const to = ctx.createOscillator();
    to.type = 'sawtooth';
    const tf = ctx.createBiquadFilter();
    tf.type = 'bandpass';
    tf.frequency.value = 2600;
    tf.Q.value = 4;
    const tg = ctx.createGain();
    tg.gain.value = 0;
    to.connect(tf).connect(tg).connect(master);
    to.start();
    this.rotor = { n: rn, chop, depth, o: to, g: tg };
  }

  /** @param {{ key: string, large: boolean, air?: boolean }} v the vehicle in use */
  setVehicle(v) {
    this.large = !!v.large;
    this.kind = v.air ? 'heli' : v.key;
  }

  setVolume(v) {
    this.volume = v;
    if (this.master) this.master.gain.setTargetAtTime(v, this.ctx.currentTime, 0.05);
  }

  suspend() {
    if (this.ctx && this.ctx.state === 'running') this.ctx.suspend().catch(() => {});
  }

  resume() {
    if (this.ctx && this.ctx.state === 'suspended') this.ctx.resume().catch(() => {});
  }

  destroy() {
    if (this.ctx) this.ctx.close().catch(() => {});
    this.ctx = null;
  }

  /** Short tone. */
  beep(freq, dur = 0.08, type = 'sine', gain = 0.2, when = 0) {
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running') return;
    const t = ctx.currentTime + when;
    const o = ctx.createOscillator();
    o.type = type;
    o.frequency.value = freq;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(gain, t + 0.008);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g).connect(this.master);
    o.start(t);
    o.stop(t + dur + 0.02);
  }

  thud(strength) {
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running') return;
    const t = ctx.currentTime;
    const s = ctx.createBufferSource();
    s.buffer = this.noise;
    const f = ctx.createBiquadFilter();
    f.type = 'lowpass';
    f.frequency.value = 500;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.9 * strength, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.28);
    s.connect(f).connect(g).connect(this.master);
    s.start(t, Math.random());
    s.stop(t + 0.3);
  }

  cue(name) {
    if (name === 'step') {
      this.beep(880, 0.09, 'sine', 0.12);
      this.beep(1320, 0.12, 'sine', 0.1, 0.07);
    } else if (name === 'penalty') {
      this.beep(196, 0.22, 'square', 0.12);
      this.beep(147, 0.3, 'square', 0.12, 0.14);
    } else if (name === 'pass') {
      [523, 659, 784, 1047].forEach((f, i) => this.beep(f, 0.22, 'triangle', 0.16, i * 0.12));
    } else if (name === 'fail') {
      [392, 330, 262].forEach((f, i) => this.beep(f, 0.3, 'triangle', 0.16, i * 0.18));
    } else if (name === 'notice') {
      this.beep(660, 0.06, 'square', 0.07);
      this.beep(660, 0.06, 'square', 0.07, 0.11);
    } else if (name === 'click') {
      this.beep(1500, 0.025, 'square', 0.05);
    } else if (name === 'start') {
      this.beep(140, 0.5, 'sawtooth', 0.12);
    }
  }

  /** Follow the vehicle state every frame. */
  update(hud, active) {
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running') return;
    const t = ctx.currentTime;
    const set = (param, v, tc = 0.06) => param.setTargetAtTime(v, t, tc);
    const on = active && this.kind !== 'heli' && hud[HUD.ENGINE] > 0.5 && hud[HUD.ON_FOOT] < 0.5;
    const ev = hud[HUD.EV_MODE] > 0.5;
    const rpm = Math.max(500, hud[HUD.RPM]);
    const load = hud[HUD.LOAD];
    const speed = active && hud[HUD.ON_FOOT] < 0.5 ? hud[HUD.SPEED] : 0;
    const base = (rpm / 60) * (this.large ? 1.5 : 2);
    set(this.engine.o1.frequency, base);
    set(this.engine.o2.frequency, base * 0.5 * 1.006);
    set(this.engine.f.frequency, 180 + rpm * (0.16 + 0.34 * load));
    set(this.engine.g.gain, on && !ev ? 0.05 + 0.1 * load : 0, 0.12);
    set(this.rumble.g.gain, on && !ev ? (this.large ? 0.5 : 0.16) * (0.5 + 0.5 * load) : 0, 0.12);
    set(this.rumble.f.frequency, (this.large ? 90 : 140) + rpm * 0.03);
    set(this.whine.o.frequency, 260 + speed * 22);
    set(this.whine.g.gain, on && ev && speed > 0.5 ? Math.min(0.035, 0.008 + speed * 0.0012) : 0, 0.1);
    set(this.road.g.gain, Math.min(0.5, speed / 90));
    set(this.road.f.frequency, 300 + speed * 9);
    set(this.skid.g.gain, active ? Math.min(0.5, hud[HUD.SKID] * 0.6) : 0, 0.04);
    set(this.horn.gain, active && hud[HUD.HORN] > 0.5 ? 0.16 : 0, 0.015);

    // Emergency vehicles: the two-tone of a patrol car, the rising wail of a fire engine.
    const wail = active && this.kind !== 'heli' && hud[HUD.BEACON] > 0.5 && hud[HUD.ON_FOOT] < 0.5;
    if (wail) {
      const f = this.kind === 'fire' ? 420 + 380 * Math.abs(Math.sin(t * 0.55)) : t % 1.3 < 0.65 ? 960 : 770;
      set(this.siren.o.frequency, f, this.kind === 'fire' ? 0.05 : 0.008);
    }
    set(this.siren.g.gain, wail ? 0.045 : 0, 0.05);
    const spin = active ? hud[HUD.ROTOR] : 0;
    set(this.rotor.chop.frequency, 1 + 10.25 * spin);
    set(this.rotor.n.g.gain, 0.55 * spin, 0.1);
    set(this.rotor.depth.gain, 0.4 * spin, 0.1);
    set(this.rotor.o.frequency, 300 + 2300 * spin, 0.1);
    set(this.rotor.g.gain, 0.02 * spin, 0.1);

    const blink = hud[HUD.BLINK];
    if (active && blink !== this.prev.blink) this.beep(blink > 0.5 ? 1250 : 950, 0.02, 'square', 0.06);
    this.prev.blink = blink;
    const hit = hud[HUD.HIT];
    if (active && hit > this.prev.hit + 0.15) this.thud(hit);
    this.prev.hit = hit;
  }
}
