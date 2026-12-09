// Settings and progress, kept in localStorage on this device only.
//
// Everything read back is treated as untrusted. Other pages on the same origin, an extension
// or an interrupted write can leave anything there, and one bad value must not stop the app:
// `read()` rebuilds the state field by field and drops whatever does not fit.

const KEY = 'wakaba-drive.v1';
const STEER = ['auto', 'tilt', 'wheel', 'buttons'];

const DEFAULTS = {
  steer: 'auto',
  sens: 1,
  env: 0,
  quality: 1,
  volume: 0.7,
  vehicle: 0,
  cam: 0,
};

let cache = null;

function isObj(v) {
  return v !== null && typeof v === 'object' && !Array.isArray(v);
}

function has(obj, key) {
  return Object.prototype.hasOwnProperty.call(obj, key);
}

/** A Google profile picture address, or '' for anything else. */
export function safePicture(url) {
  return typeof url === 'string' && url.length < 600 && /^https:\/\/lh[3-6]\.googleusercontent\.com\//.test(url) ? url : '';
}

function cleanSettings(raw) {
  const s = isObj(raw) ? raw : {};
  const out = { ...DEFAULTS, paint: {} };
  for (const k of Object.keys(DEFAULTS)) {
    if (k === 'steer') {
      if (STEER.includes(s.steer)) out.steer = s.steer;
    } else if (typeof s[k] === 'number' && Number.isFinite(s[k])) {
      out[k] = s[k];
    }
  }
  if (isObj(s.paint)) {
    for (const k of Object.keys(s.paint).slice(0, 32)) {
      if (Number.isInteger(s.paint[k]) && s.paint[k] >= 0 && s.paint[k] < 256) out.paint[k] = s.paint[k];
    }
  }
  return out;
}

function cleanEntry(e) {
  if (!isObj(e) || typeof e.best !== 'number' || !Number.isFinite(e.best)) return null;
  const time = typeof e.time === 'number' && Number.isFinite(e.time) && e.time > 0 ? Math.round(e.time) : 0;
  return { best: Math.min(100, Math.max(0, Math.round(e.best))), passed: e.passed === true, time };
}

function cleanProgress(raw) {
  const out = {};
  if (isObj(raw)) {
    for (const k of Object.keys(raw).slice(0, 200)) {
      const e = /^[a-z_]{1,24}:(car|large)$/.test(k) ? cleanEntry(raw[k]) : null;
      if (e) out[k] = e;
    }
  }
  return out;
}

function cleanUsers(raw) {
  const out = {};
  if (isObj(raw)) {
    for (const id of Object.keys(raw).slice(0, 50)) {
      if (/^(guest|u:[0-9a-f]{32}|g:[0-9]{1,40})$/.test(id) && isObj(raw[id])) out[id] = { progress: cleanProgress(raw[id].progress) };
    }
  }
  return out;
}

// `id` is a one-way hash of the Google account ID (see app.js). `sub` only appears in data
// saved by the first release, which stored the ID itself; `adopt()` replaces it.
function cleanUser(raw) {
  if (!isObj(raw)) return null;
  const name = typeof raw.name === 'string' ? raw.name.slice(0, 80) : '';
  const picture = safePicture(raw.picture);
  if (typeof raw.id === 'string' && /^[0-9a-f]{32}$/.test(raw.id)) return { id: raw.id, name, picture };
  if (typeof raw.sub === 'string' && /^[0-9]{1,40}$/.test(raw.sub)) return { sub: raw.sub, name, picture };
  return null;
}

function read() {
  if (cache) return cache;
  let data = null;
  try {
    data = JSON.parse(localStorage.getItem(KEY) || 'null');
  } catch {
    data = null;
  }
  if (!isObj(data)) data = {};
  cache = { settings: cleanSettings(data.settings), user: cleanUser(data.user), users: cleanUsers(data.users) };
  return cache;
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
  const s = read();
  s.settings = cleanSettings({ ...s.settings, [key]: value });
  write();
}

export function user() {
  return read().user;
}

function uid() {
  const u = read().user;
  if (!u) return 'guest';
  return u.id ? `u:${u.id}` : `g:${u.sub}`;
}

function record(id) {
  const s = read();
  if (!has(s.users, id)) s.users[id] = { progress: {} };
  return s.users[id];
}

/** Whether result `a` should replace `b`: a pass beats a fail, then score, then time. */
function beats(a, b) {
  if (!b) return true;
  if (a.passed !== b.passed) return a.passed;
  if (a.best !== b.best) return a.best > b.best;
  return (a.time || Infinity) < (b.time || Infinity);
}

/** Move every result of record `from` into record `to`, keeping the better one of each. */
function moveInto(to, from) {
  const s = read();
  if (to === from || !has(s.users, from)) return;
  const target = record(to).progress;
  const source = s.users[from].progress;
  for (const k of Object.keys(source)) {
    if (beats(source[k], target[k])) target[k] = { ...source[k] };
  }
  delete s.users[from];
}

/** The Google account ID saved by the first release, if this device still holds one. */
export function legacySub() {
  const u = read().user;
  return u && !u.id && u.sub ? u.sub : '';
}

/** Replace a stored Google account ID by its hash, here and as the key of its results. */
export function adopt(id) {
  const s = read();
  const sub = legacySub();
  if (!sub || !/^[0-9a-f]{32}$/.test(id)) return;
  moveInto(`u:${id}`, `g:${sub}`);
  s.user = { id, name: s.user.name, picture: s.user.picture };
  write();
}

/**
 * Sign in. Results earned before signing in move into the account, so they follow the person
 * who earned them and are not handed to the next account used on this device.
 * @param {{ id: string, sub?: string, name?: string, picture?: string } | null} u `sub` is only
 *   used to find results saved under it by the first release; it is not stored.
 */
export function setUser(u) {
  const s = read();
  s.user = u ? cleanUser({ id: u.id, name: u.name, picture: u.picture }) : null;
  if (s.user) {
    if (typeof u.sub === 'string' && /^[0-9]{1,40}$/.test(u.sub)) moveInto(uid(), `g:${u.sub}`);
    moveInto(uid(), 'guest');
  }
  write();
}

/** Sign out and delete everything kept on this device for the account. */
export function forgetUser() {
  const s = read();
  if (s.user) delete s.users[uid()];
  s.user = null;
  write();
}

export function progress() {
  return record(uid()).progress;
}

/** Store a lesson result; returns true when it is a pass that improves on the stored result. */
export function saveResult(lessonKey, large, score, passed, time) {
  const p = record(uid()).progress;
  const k = `${lessonKey}:${large ? 'large' : 'car'}`;
  const next = cleanEntry({ best: score, passed: passed === true, time });
  if (!next) return false;
  const old = has(p, k) ? p[k] : null;
  if (!beats(next, old)) return false;
  p[k] = next;
  write();
  return next.passed && (!old || !old.passed || next.best > old.best);
}

export function bestFor(lessonKey, large) {
  const p = progress();
  const k = `${lessonKey}:${large ? 'large' : 'car'}`;
  return has(p, k) ? p[k] : null;
}
