//! Wakaba Drive engine: course generation, vehicle physics, lessons and the data the
//! WebGPU renderer needs each frame. Compiled to WebAssembly without any bindings
//! generator: the exports below are plain C ABI functions and the host reads results
//! straight out of linear memory.

pub mod course;
pub mod game;
pub mod lesson;
pub mod math;
pub mod mesh;
pub mod physics;
pub mod peds;
pub mod props;
pub mod town;
pub mod vehicle;
pub mod world_mesh;

use core::cell::UnsafeCell;
use game::Game;

struct Slot(UnsafeCell<Option<Game>>);
// The module is single threaded: the host calls exports from one thread only.
unsafe impl Sync for Slot {}
static GAME: Slot = Slot(UnsafeCell::new(None));

fn game() -> &'static mut Game {
    // SAFETY: single-threaded host, and no export keeps a reference across calls.
    unsafe {
        let slot = &mut *GAME.0.get();
        if slot.is_none() {
            *slot = Some(Game::new());
        }
        slot.as_mut().unwrap()
    }
}

#[no_mangle]
pub extern "C" fn init() {
    game();
}

// --- Static geometry.
#[no_mangle]
pub extern "C" fn verts_ptr() -> *const u8 {
    game().verts.as_ptr() as *const u8
}
#[no_mangle]
pub extern "C" fn verts_bytes() -> u32 {
    (game().verts.len() * core::mem::size_of::<mesh::Vertex>()) as u32
}
#[no_mangle]
pub extern "C" fn indices_ptr() -> *const u32 {
    game().indices.as_ptr()
}
#[no_mangle]
pub extern "C" fn indices_count() -> u32 {
    game().indices.len() as u32
}
#[no_mangle]
pub extern "C" fn mesh_table_ptr() -> *const u32 {
    game().mesh_table.as_ptr()
}
#[no_mangle]
pub extern "C" fn mesh_count() -> u32 {
    (game().mesh_table.len() / 4) as u32
}
#[no_mangle]
pub extern "C" fn meta_ptr() -> *const u8 {
    game().meta.as_ptr()
}
#[no_mangle]
pub extern "C" fn meta_len() -> u32 {
    game().meta.len() as u32
}

// --- Per frame.
#[no_mangle]
pub extern "C" fn set_input(steer: f32, throttle: f32, brake: f32, walk_f: f32, walk_s: f32, run: f32, lift: f32) {
    let ok = |v: f32, lo: f32, hi: f32| if v.is_finite() { v.clamp(lo, hi) } else { 0.0 };
    game().input = game::Input {
        steer: ok(steer, -1.0, 1.0),
        throttle: ok(throttle, 0.0, 1.0),
        brake: ok(brake, 0.0, 1.0),
        walk_f: ok(walk_f, -1.0, 1.0),
        walk_s: ok(walk_s, -1.0, 1.0),
        run: ok(run, 0.0, 1.0),
        lift: ok(lift, -1.0, 1.0),
    };
}
#[no_mangle]
pub extern "C" fn look(dx: f32, dy: f32) {
    if dx.is_finite() && dy.is_finite() {
        game().look(dx.clamp(-1.0, 1.0), dy.clamp(-1.0, 1.0));
    }
}
#[no_mangle]
pub extern "C" fn frame(dt: f32, aspect: f32) {
    game().frame(dt, aspect);
}
#[no_mangle]
pub extern "C" fn command(code: u32, arg: i32) {
    game().command(code.min(255) as u8, arg);
}
#[no_mangle]
pub extern "C" fn globals_ptr() -> *const f32 {
    game().globals.as_ptr()
}
#[no_mangle]
pub extern "C" fn inst_ptr() -> *const f32 {
    game().inst.as_ptr()
}
#[no_mangle]
pub extern "C" fn inst_count() -> u32 {
    (game().inst.len() / game::INST_F32) as u32
}
#[no_mangle]
pub extern "C" fn draws_ptr() -> *const u32 {
    game().draws.as_ptr()
}
#[no_mangle]
pub extern "C" fn draws_count() -> u32 {
    (game().draws.len() / 4) as u32
}
#[no_mangle]
pub extern "C" fn hud_ptr() -> *const f32 {
    game().hud.as_ptr()
}
#[no_mangle]
pub extern "C" fn route_ptr() -> *const f32 {
    game().route.as_ptr()
}
#[no_mangle]
pub extern "C" fn route_len() -> u32 {
    game().route.len() as u32
}
#[no_mangle]
pub extern "C" fn log_ptr() -> *const i32 {
    game().log.as_ptr()
}

// --- Mode changes.
#[no_mangle]
pub extern "C" fn to_menu() {
    game().to_menu();
}
#[no_mangle]
pub extern "C" fn select_vehicle(i: u32) {
    game().select_vehicle(i as usize);
}
#[no_mangle]
pub extern "C" fn start_lesson(id: u32, demo: u32) -> u32 {
    game().start_lesson(id as usize, demo != 0) as u32
}
#[no_mangle]
pub extern "C" fn start_free() {
    game().start_free();
}
#[no_mangle]
pub extern "C" fn set_env(e: u32) {
    game().set_env(e.min(3) as u8);
}
#[no_mangle]
pub extern "C" fn set_paused(p: u32) {
    game().paused = p != 0;
}
#[no_mangle]
pub extern "C" fn set_paint(r: f32, g: f32, b: f32) {
    if r.is_finite() && g.is_finite() && b.is_finite() {
        game().set_paint(r, g, b);
    }
}
/// Fixed camera for screenshots; `on = 0` returns to the normal cameras.
#[no_mangle]
pub extern "C" fn photo_cam(on: u32, ex: f32, ey: f32, ez: f32, tx: f32, ty: f32, tz: f32, fov: f32) {
    let ok = [ex, ey, ez, tx, ty, tz, fov].iter().all(|v| v.is_finite());
    game().photo = if on != 0 && ok {
        Some((math::v3(ex, ey, ez), math::v3(tx, ty, tz), fov.clamp(5.0, 120.0)))
    } else {
        None
    };
}
/// Free drive only: puts the vehicle in use at a ground point, running, in drive. For
/// screenshots and tests.
#[no_mangle]
pub extern "C" fn place(x: f32, z: f32, yaw: f32) {
    if x.is_finite() && z.is_finite() && yaw.is_finite() {
        game().place_active(math::v2(x, z), yaw);
    }
}
