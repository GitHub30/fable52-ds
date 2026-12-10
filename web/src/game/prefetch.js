// While the visitor reads the page, fetch what the game shows first: the full model of the
// vehicle they will drive and the street trees. On a computer, every other model the game can
// ask for at the chosen quality follows. The service worker keeps the files, so the game finds
// them at once instead of showing stand-in shapes.

import { FAR_SIDE, NEAR_SIDE, modelFiles } from './models.js';

// The order of the engine's vehicle list (engine/src/vehicle.rs): the saved `vehicle` setting
// is an index into it.
const VEHICLES = ['hybrid', 'kei', 'truck_m', 'truck_l', 'bus', 'minivan', 'police', 'fire', 'heli', 'evbus'];
const TREES = ['tree_broad', 'tree_cherry', 'tree_conifer'];

let playing = false;

/**
 * The game has started. Its own loader takes over the files it needs; fetching everything
 * goes on behind it at low priority.
 */
export function stopPrefetch() {
  playing = true;
}

/** Whether the model cache of the service worker already holds a file. */
async function held(url) {
  try {
    return !!(await (await caches.open('wakaba-drive-models')).match(url));
  } catch {
    return false;
  }
}

const idle = () => new Promise((resolve) => (window.requestIdleCallback ? requestIdleCallback(() => resolve(), { timeout: 2000 }) : setTimeout(resolve, 200)));

/**
 * @param {string} base address of the model files
 * @param {{ vehicle?: number, quality?: number }} settings saved game settings
 * @param {boolean} all also every other vehicle, light and full (about 16 to 39 MB by quality)
 */
export async function prefetchModels(base, settings, all = false) {
  const q = Number.isInteger(settings.quality) ? Math.min(2, Math.max(0, settings.quality)) : 1;
  const side = NEAR_SIDE[q];
  const key = VEHICLES[settings.vehicle] || VEHICLES[0];
  const list = [...modelFiles(key, true, side), ...TREES.flatMap((k) => modelFiles(k, true, side))];
  if (all) {
    // The light models of the parked vehicles first: the game shows them from the start.
    for (const k of VEHICLES) list.push(...modelFiles(k, false, FAR_SIDE[q]));
    for (const k of VEHICLES) list.push(...modelFiles(k, true, side));
  }
  const files = [...new Set(list)];
  for (const f of files) {
    await idle();
    // A tab in the background waits rather than spending the connection unseen.
    while (document.hidden) await new Promise((resolve) => document.addEventListener('visibilitychange', resolve, { once: true }));
    if (playing && !all) return;
    const url = new URL(f, base).href;
    if (await held(url)) continue;
    try {
      const res = await fetch(url, { priority: 'low' });
      if (!res.ok) return;
      await res.arrayBuffer();
    } catch {
      return; // offline or gone: the game loads what it needs when it starts
    }
  }
}
