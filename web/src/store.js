// Settings and progress, kept in localStorage on this device only.

const KEY = 'wakaba-drive.v1';

const DEFAULTS = {
  settings: {
    steer: 'auto', // auto | tilt | wheel | buttons
    sens: 1,
    env: 0,
    quality: 1,
    volume: 0.7,
    vehicle: 0,
    paint: {},
    cam: 0,
  },
  user: null, // { sub, name, picture }
  users: {}, // uid -> { progress: { "<lesson>:<car|large>": { best, passed, time } } }
};

let cache = null;

function read() {
  if (cache) return cache;
  let data = {};
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) data = JSON.parse(raw) || {};
  } catch {
    data = {};
  }
  if (typeof data !== 'object' || Array.isArray(data)) data = {};
  cache = {
    settings: { ...DEFAULTS.settings, ...(isObj(data.settings) ? data.settings : {}) },
    user: isObj(data.user) && typeof data.user.sub === 'string' ? data.user : null,
    users: isObj(data.users) ? data.users : {},
  };
  if (!isObj(cache.settings.paint)) cache.settings.paint = {};
  return cache;
}

function isObj(v) {
  return v !== null && typeof v === 'object' && !Array.isArray(v);
}

function write() {
  try {
    localStorage.setItem(KEY, JSON.stringify(cache));
  } catch {
    // Storage may be full or blocked; the app keeps working without persistence.
  }
}

export function settings() {
  return read().settings;
}

export function setSetting(key, value) {
  read().settings[key] = value;
  write();
}

export function user() {
  return read().user;
}

function uid() {
  const u = read().user;
  return u ? `g:${u.sub}` : 'guest';
}

function record(id) {
  const s = read();
  if (!Object.prototype.hasOwnProperty.call(s.users, id) || !isObj(s.users[id])) s.users[id] = { progress: {} };
  if (!isObj(s.users[id].progress)) s.users[id].progress = {};
  return s.users[id];
}

/** Sign in: the guest's progress is merged into the account's record. */
export function setUser(u) {
  const s = read();
  s.user = u ? { sub: String(u.sub), name: String(u.name || ''), picture: String(u.picture || '') } : null;
  if (s.user) {
    const guest = record('guest').progress;
    const mine = record(uid()).progress;
    for (const k of Object.keys(guest)) {
      const a = guest[k];
      const b = mine[k];
      if (!b || (a.best || 0) > (b.best || 0)) mine[k] = a;
    }
  }
  write();
}

export function progress() {
  return record(uid()).progress;
}

/** Store a lesson result; returns true when it is a new best score. */
export function saveResult(lessonKey, large, score, passed, time) {
  const p = record(uid()).progress;
  const k = `${lessonKey}:${large ? 'large' : 'car'}`;
  const old = p[k];
  const better = !old || score > old.best || (score === old.best && time < (old.time || Infinity));
  if (better) p[k] = { best: score, passed: passed || (old ? !!old.passed : false), time: Math.round(time) };
  else if (passed && !old.passed) old.passed = true;
  write();
  return !old ? passed : score > old.best;
}

export function bestFor(lessonKey, large) {
  return progress()[`${lessonKey}:${large ? 'large' : 'car'}`] || null;
}
