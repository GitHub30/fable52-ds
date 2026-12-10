// Wakaba Drive ranking: a Cloudflare Worker on D1.
//   GET  /v1/top?board=<lesson>:<car|large>[&player=<id>]  best runs, and the player's own place
//   POST /v1/scores {player, name, board, score, time}     keep a passing run if it is a new best
// Runs are reported by the browser, so this keeps out malformed and implausible entries and
// floods; it cannot prove a run really happened.

const LESSONS = ['engine', 'loop', 'scurve', 'crank', 'hill', 'crossing', 'signal', 'turn', 'parallel', 'exam'];
const ORIGINS = ['https://github30.github.io', 'http://localhost:8080', 'http://127.0.0.1:8080', 'http://127.0.0.1:8765'];
const TOP = 20;
const MIN_TIME = 5; // seconds: no lesson can be passed faster
const MAX_TIME = 3600;
const PER_HOUR = 60; // submissions per address

const enc = new TextEncoder();
async function sha256(text) {
  const d = new Uint8Array(await crypto.subtle.digest('SHA-256', enc.encode(text)));
  return Array.from(d, (b) => b.toString(16).padStart(2, '0')).join('');
}

function cors(req) {
  const o = req.headers.get('Origin');
  const h = { Vary: 'Origin' };
  if (o && ORIGINS.includes(o)) {
    h['Access-Control-Allow-Origin'] = o;
    h['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS';
    h['Access-Control-Allow-Headers'] = 'Content-Type';
    h['Access-Control-Max-Age'] = '86400';
  }
  return h;
}

function json(req, status, body, extra = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', 'X-Content-Type-Options': 'nosniff', ...cors(req), ...extra },
  });
}

function board(v) {
  if (typeof v !== 'string') return null;
  const [lesson, cls, rest] = v.split(':');
  return rest === undefined && LESSONS.includes(lesson) && (cls === 'car' || cls === 'large') ? v : null;
}

/** A display name: printable, single line, at most 12 characters. */
function cleanName(v) {
  if (typeof v !== 'string') return null;
  const s = v
    .normalize('NFKC')
    .replace(/[\p{C}\p{Zl}\p{Zp}]/gu, '')
    .replace(/\s+/g, ' ')
    .trim();
  const chars = Array.from(s);
  if (!chars.length || chars.length > 12) return null;
  return s;
}

const playerOk = (v) => typeof v === 'string' && /^[0-9a-f]{32}$/.test(v);

async function place(db, b, score, timeMs, at) {
  const r = await db
    .prepare('SELECT COUNT(*) AS n FROM scores WHERE board = ?1 AND (score > ?2 OR (score = ?2 AND (time_ms < ?3 OR (time_ms = ?3 AND at < ?4))))')
    .bind(b, score, timeMs, at)
    .first();
  return r.n + 1;
}

async function top(req, env, url) {
  const b = board(url.searchParams.get('board'));
  if (!b) return json(req, 400, { error: 'board' });
  const db = env.DB;
  const { results } = await db.prepare('SELECT name, score, time_ms, at FROM scores WHERE board = ?1 ORDER BY score DESC, time_ms ASC, at ASC LIMIT ?2').bind(b, TOP).all();
  const total = (await db.prepare('SELECT COUNT(*) AS n FROM scores WHERE board = ?1').bind(b).first()).n;
  let me = null;
  const player = url.searchParams.get('player');
  if (playerOk(player)) {
    const row = await db.prepare('SELECT name, score, time_ms, at FROM scores WHERE board = ?1 AND player = ?2').bind(b, await sha256(player)).first();
    if (row) me = { rank: await place(db, b, row.score, row.time_ms, row.at), name: row.name, score: row.score, time: row.time_ms / 1000 };
  }
  const entries = results.map((r, i) => ({ rank: i + 1, name: r.name, score: r.score, time: r.time_ms / 1000, at: r.at }));
  return json(req, 200, { board: b, total, entries, me }, { 'Cache-Control': 'no-store' });
}

async function submit(req, env) {
  const o = req.headers.get('Origin');
  if (!o || !ORIGINS.includes(o)) return json(req, 403, { error: 'origin' });
  const len = Number(req.headers.get('Content-Length') || 0);
  if (len > 1024) return json(req, 413, { error: 'size' });
  let body;
  try {
    const text = await req.text();
    if (text.length > 1024) return json(req, 413, { error: 'size' });
    body = JSON.parse(text);
  } catch {
    return json(req, 400, { error: 'json' });
  }
  const b = board(body.board);
  const name = cleanName(body.name);
  const score = body.score;
  const time = body.time;
  if (!b || !name || !playerOk(body.player)) return json(req, 400, { error: 'fields' });
  if (!Number.isInteger(score) || score < 0 || score > 100) return json(req, 400, { error: 'score' });
  if (typeof time !== 'number' || !Number.isFinite(time) || time < MIN_TIME || time > MAX_TIME) return json(req, 400, { error: 'time' });

  const db = env.DB;
  const now = Date.now();
  const ip = req.headers.get('CF-Connecting-IP') || '';
  const who = await sha256(`${env.SALT || ''}:${new Date(now).toISOString().slice(0, 10)}:${ip}`);
  await db.prepare('DELETE FROM hits WHERE at < ?1').bind(now - 3600_000).run();
  const n = (await db.prepare('SELECT COUNT(*) AS n FROM hits WHERE who = ?1').bind(who).first()).n;
  if (n >= PER_HOUR) return json(req, 429, { error: 'busy' }, { 'Retry-After': '600' });
  await db.prepare('INSERT INTO hits (who, at) VALUES (?1, ?2)').bind(who, now).run();

  const player = await sha256(body.player);
  const timeMs = Math.round(time * 1000);
  const old = await db.prepare('SELECT score, time_ms, at FROM scores WHERE board = ?1 AND player = ?2').bind(b, player).first();
  const better = !old || score > old.score || (score === old.score && timeMs < old.time_ms);
  if (better) {
    await db
      .prepare('INSERT INTO scores (board, player, name, score, time_ms, at) VALUES (?1, ?2, ?3, ?4, ?5, ?6) ON CONFLICT (board, player) DO UPDATE SET name = ?3, score = ?4, time_ms = ?5, at = ?6')
      .bind(b, player, name, score, timeMs, now)
      .run();
  } else if (old) {
    await db.prepare('UPDATE scores SET name = ?3 WHERE board = ?1 AND player = ?2').bind(b, player, name).run();
  }
  const kept = better ? { score, time_ms: timeMs, at: now } : old;
  const rank = await place(db, b, kept.score, kept.time_ms, kept.at);
  const total = (await db.prepare('SELECT COUNT(*) AS n FROM scores WHERE board = ?1').bind(b).first()).n;
  return json(req, 200, { best: better, rank, total, score: kept.score, time: kept.time_ms / 1000 });
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    try {
      if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors(req) });
      if (url.pathname === '/v1/top' && req.method === 'GET') return await top(req, env, url);
      if (url.pathname === '/v1/scores' && req.method === 'POST') return await submit(req, env);
      return json(req, 404, { error: 'not found' });
    } catch (e) {
      return json(req, 500, { error: 'server' });
    }
  },
};
