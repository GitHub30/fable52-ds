// While the visitor reads the page, fetch what the game shows first: the full model of the
// vehicle they will drive and the street trees. The service worker keeps the files, so the
// game finds them at once instead of showing stand-in shapes for the first seconds.

import { NEAR_SIDE, modelFiles } from './models.js';

// The order of the engine's vehicle list (engine/src/vehicle.rs): the saved `vehicle` setting
// is an index into it.
const VEHICLES = ['hybrid', 'kei', 'truck_m', 'truck_l', 'bus', 'minivan', 'police', 'fire', 'heli'];
const TREES = ['tree_broad', 'tree_cherry', 'tree_conifer'];

let stopped = false;

/** The game has started: its own loader takes over from here. */
export function stopPrefetch() {
  stopped = true;
}

const idle = () => new Promise((resolve) => (window.requestIdleCallback ? requestIdleCallback(() => resolve(), { timeout: 2000 }) : setTimeout(resolve, 200)));

/**
 * @param {string} base address of the model files
 * @param {{ vehicle?: number, quality?: number }} settings saved game settings
 */
export async function prefetchModels(base, settings) {
  const q = Number.isInteger(settings.quality) ? Math.min(2, Math.max(0, settings.quality)) : 1;
  const side = NEAR_SIDE[q];
  const key = VEHICLES[settings.vehicle] || VEHICLES[0];
  const files = [...modelFiles(key, true, side), ...TREES.flatMap((k) => modelFiles(k, true, side))];
  for (const f of files) {
    await idle();
    if (stopped || document.hidden) return;
    try {
      const res = await fetch(new URL(f, base));
      if (!res.ok) return;
      await res.arrayBuffer();
    } catch {
      return; // offline or gone: the game loads what it needs when it starts
    }
  }
}
