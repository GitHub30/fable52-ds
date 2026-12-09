// Loads the Rust engine (WebAssembly, no bindings generator) and exposes typed views
// on its linear memory. Views are created on demand because the memory can grow.

export const HUD = {
  MODE: 0, SPEED: 1, RPM: 2, GEAR: 3, ENGINE: 4, PBRAKE: 5, SIGNAL: 6, HAZARD: 7, BLINK: 8,
  BELT: 9, LIGHTS: 10, STEER: 11, THROTTLE: 12, BRAKE: 13, SCORE: 14, STEP: 15, STEPS: 16,
  EVENT: 17, EVENT_AGE: 18, NOTICE: 19, NOTICE_AGE: 20, LESSON: 21, DONE: 22, FAILED: 23,
  PASSED: 24, TIME: 25, DIST: 26, CAM: 27, ON_FOOT: 28, CAN_ENTER: 29, X: 30, Z: 31, YAW: 32,
  DEMO: 33, LIGHT0: 34, LIGHT1: 35, ROUTE_VER: 36, VEHICLE: 37, EV_MODE: 38, SKID: 39,
  LOAD: 40, HIT: 41, HORN: 42, OFFROUTE: 43, NIGHT: 44, MIRRORS: 45, FAIL_EV: 46, LOG_LEN: 47,
  ACCEL: 48, STEP_AGE: 49, SURFACE: 50, MAX_RPM: 51, CAN_EXIT: 52, ENV: 53, MIRROR_KIND: 54,
  ALT: 55, ROTOR: 56, AIR: 57, BEACON: 58, CAN_BEACON: 59, LANDED: 60,
};

export const CMD = {
  ENGINE: 1, GEAR: 2, PBRAKE: 3, SIGNAL: 4, HAZARD: 5, BELT: 6, LIGHTS: 7, HORN: 8,
  CAMERA: 9, EXIT: 10, RESET: 11, BEACON: 12,
};

export const MODE = { MENU: 0, LESSON: 1, FREE: 2, RESULT: 3 };

/** Step keys of a lesson for a vehicle, or null when that vehicle cannot take it. */
export function stepsFor(meta, vehicle, lesson) {
  const v = meta.vehicles[vehicle];
  const l = meta.lessons[lesson];
  if (!v || !l || (v.lessons && !v.lessons[lesson])) return null;
  return (v.large ? l.large : l.car) || null;
}

export async function loadEngine(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`engine download failed (${res.status})`);
  let instance;
  try {
    ({ instance } = await WebAssembly.instantiateStreaming(res.clone(), {}));
  } catch {
    // Servers that do not label .wasm correctly.
    ({ instance } = await WebAssembly.instantiate(await res.arrayBuffer(), {}));
  }
  const x = instance.exports;
  x.init();
  const buf = () => x.memory.buffer;
  const meta = JSON.parse(new TextDecoder().decode(new Uint8Array(buf(), x.meta_ptr(), x.meta_len())));
  const sizes = meta.sizes;
  return {
    x,
    meta,
    verts: () => new Uint8Array(buf(), x.verts_ptr(), x.verts_bytes()),
    indices: () => new Uint32Array(buf(), x.indices_ptr(), x.indices_count()),
    meshTable: () => new Uint32Array(buf(), x.mesh_table_ptr(), x.mesh_count() * 4),
    globals: () => new Float32Array(buf(), x.globals_ptr(), sizes.globals * sizes.slots),
    inst: () => new Float32Array(buf(), x.inst_ptr(), x.inst_count() * sizes.inst),
    draws: () => new Uint32Array(buf(), x.draws_ptr(), x.draws_count() * 4),
    hud: () => new Float32Array(buf(), x.hud_ptr(), sizes.hud),
    route: () => new Float32Array(buf(), x.route_ptr(), x.route_len()).slice(),
    log: (n) => new Int32Array(buf(), x.log_ptr(), n * 2).slice(),
  };
}
