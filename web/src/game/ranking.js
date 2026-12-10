// Online ranking: best passing runs per lesson and vehicle class, kept by a small Cloudflare
// Worker (server/ranking). Nothing is sent until the player chooses a name and enters a run;
// after that, new passes are entered by themselves under the same name.

export const RANKING_URL = 'https://wakaba-drive-ranking.6j.workers.dev';
const KEY = 'wakaba-drive-ranking';
const TIMEOUT = 8000;

function load() {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) || '{}');
    return raw && typeof raw === 'object' ? raw : {};
  } catch {
    return {};
  }
}

function save(s) {
  try {
    localStorage.setItem(KEY, JSON.stringify(s));
  } catch {
    // Private mode or full storage: the ranking still works for this visit.
  }
}

/** Random ID of this browser on the boards; only its hash is stored on the server. */
function player() {
  const s = load();
  if (typeof s.player === 'string' && /^[0-9a-f]{32}$/.test(s.player)) return s.player;
  const b = crypto.getRandomValues(new Uint8Array(16));
  s.player = Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('');
  save(s);
  return s.player;
}

/** The same rules as the server: printable, single line, 1 to 12 characters. */
export function cleanName(v) {
  const s = String(v || '')
    .normalize('NFKC')
    .replace(/[\p{C}\p{Zl}\p{Zp}]/gu, '')
    .replace(/\s+/g, ' ')
    .trim();
  const chars = Array.from(s);
  return chars.length && chars.length <= 12 ? s : '';
}

/** The name entered last, or '' while the player has not joined the ranking. */
export function rankName() {
  const n = load().name;
  return typeof n === 'string' ? cleanName(n) : '';
}

export function setRankName(name) {
  const s = load();
  s.name = cleanName(name);
  save(s);
}

/** Leave the ranking on this device: the name is forgotten, so nothing more is sent. */
export function leaveRanking() {
  const s = load();
  delete s.name;
  save(s);
}

export const boardOf = (lessonKey, large) => `${lessonKey}:${large ? 'large' : 'car'}`;

async function call(path, init) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), TIMEOUT);
  try {
    const res = await fetch(RANKING_URL + path, { ...init, signal: ctl.signal, credentials: 'omit', referrerPolicy: 'no-referrer' });
    const body = await res.json().catch(() => null);
    if (!res.ok || !body) throw new Error((body && body.error) || `HTTP ${res.status}`);
    return body;
  } finally {
    clearTimeout(timer);
  }
}

/**
 * The best runs of a board, and this player's place when they have one.
 * @returns {Promise<{ total: number, entries: Array<{rank:number,name:string,score:number,time:number}>, me: null | {rank:number,score:number,time:number} }>}
 */
export function top(board) {
  return call(`/v1/top?board=${encodeURIComponent(board)}&player=${player()}`, { method: 'GET' });
}

/**
 * Enter a passing run. The server keeps it if it beats this player's best on the board.
 * @returns {Promise<{ best: boolean, rank: number, total: number, score: number, time: number }>}
 */
export function submit(board, name, score, time) {
  return call('/v1/scores', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ player: player(), name, board, score, time: Math.round(time * 1000) / 1000 }),
  });
}
