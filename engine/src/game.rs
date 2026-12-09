//! Game state: vehicles, the player on foot, lessons, cameras and the per-frame
//! data handed to the renderer (camera uniforms, instances, draw list, HUD values).

use crate::course::*;
use crate::lesson::*;
use crate::math::*;
use crate::mesh::*;
use crate::physics::{footprint, Gear, Vehicle};
use crate::vehicle::{build_vehicle, specs, Class, Spec};
use crate::world_mesh::{build_world, ATLAS, ATLAS_GRID};

pub const GLOBALS_F32: usize = 92;
pub const CAM_SLOTS: usize = 5;
pub const INST_F32: usize = 28;
pub const HUD_F32: usize = 64;

// Draw flags.
pub const PASS_MAIN: u32 = 1;
pub const PASS_MIRROR: u32 = 2;
pub const PASS_SHADOW: u32 = 4;
pub const TWO_SIDED: u32 = 8;
pub const BLEND: u32 = 16;
pub const GUIDE: u32 = 32;
const ALL: u32 = PASS_MAIN | PASS_MIRROR | PASS_SHADOW;

// Game modes.
pub const MODE_MENU: u8 = 0;
pub const MODE_LESSON: u8 = 1;
pub const MODE_FREE: u8 = 2;
pub const MODE_RESULT: u8 = 3;

// Camera modes.
pub const CAM_CHASE: u8 = 0;
pub const CAM_COCKPIT: u8 = 1;
pub const CAM_TOP: u8 = 2;

// Mesh ids.
const MESH_WORLD: u32 = 0;
const MESH_VEH: u32 = 1;
const MESH_CHEVRON: u32 = 21;
const MESH_ZONE: u32 = 22;
const MESH_TORSO: u32 = 23;
const MESH_ARM: u32 = 24;
const MESH_LEG: u32 = 25;

// HUD slots.
pub mod hud {
    pub const MODE: usize = 0;
    pub const SPEED: usize = 1;
    pub const RPM: usize = 2;
    pub const GEAR: usize = 3;
    pub const ENGINE: usize = 4;
    pub const PBRAKE: usize = 5;
    pub const SIGNAL: usize = 6;
    pub const HAZARD: usize = 7;
    pub const BLINK: usize = 8;
    pub const BELT: usize = 9;
    pub const LIGHTS: usize = 10;
    pub const STEER: usize = 11;
    pub const THROTTLE: usize = 12;
    pub const BRAKE: usize = 13;
    pub const SCORE: usize = 14;
    pub const STEP: usize = 15;
    pub const STEPS: usize = 16;
    pub const EVENT: usize = 17;
    pub const EVENT_AGE: usize = 18;
    pub const NOTICE: usize = 19;
    pub const NOTICE_AGE: usize = 20;
    pub const LESSON: usize = 21;
    pub const DONE: usize = 22;
    pub const FAILED: usize = 23;
    pub const PASSED: usize = 24;
    pub const TIME: usize = 25;
    pub const DIST: usize = 26;
    pub const CAM: usize = 27;
    pub const ON_FOOT: usize = 28;
    pub const CAN_ENTER: usize = 29;
    pub const X: usize = 30;
    pub const Z: usize = 31;
    pub const YAW: usize = 32;
    pub const DEMO: usize = 33;
    pub const LIGHT0: usize = 34;
    pub const LIGHT1: usize = 35;
    pub const ROUTE_VER: usize = 36;
    pub const VEHICLE: usize = 37;
    pub const EV_MODE: usize = 38;
    pub const SKID: usize = 39;
    pub const LOAD: usize = 40;
    pub const HIT: usize = 41;
    pub const HORN: usize = 42;
    pub const OFFROUTE: usize = 43;
    pub const NIGHT: usize = 44;
    pub const MIRRORS: usize = 45;
    pub const FAIL_EV: usize = 46;
    pub const LOG_LEN: usize = 47;
    pub const ACCEL: usize = 48;
    pub const STEP_AGE: usize = 49;
    pub const SURFACE: usize = 50;
    pub const MAX_RPM: usize = 51;
    pub const CAN_EXIT: usize = 52;
    pub const ENV: usize = 53;
    pub const MIRROR_KIND: usize = 54;
}

#[derive(Clone, Copy, Default)]
pub struct Input {
    /// + = right (as seen by the player).
    pub steer: f32,
    pub throttle: f32,
    pub brake: f32,
    pub walk_f: f32,
    pub walk_s: f32,
    pub run: f32,
}

pub struct Walker {
    pub p: V2,
    pub yaw: f32,
    pub speed: f32,
    pub phase: f32,
}

struct EnvSet {
    sun_el: f32,
    sun_az: f32,
    sun: [f32; 4],
    zenith: [f32; 3],
    horizon: [f32; 3],
    ground: [f32; 3],
    fog: f32,
    exposure: f32,
    night: f32,
}

const ENVS: [EnvSet; 4] = [
    // Clear day.
    EnvSet { sun_el: 50.0, sun_az: 145.0, sun: [1.0, 0.95, 0.86, 3.3], zenith: [0.13, 0.31, 0.76], horizon: [0.52, 0.70, 0.94], ground: [0.30, 0.33, 0.28], fog: 0.0007, exposure: 0.42, night: 0.0 },
    // Evening.
    EnvSet { sun_el: 11.0, sun_az: 250.0, sun: [1.0, 0.56, 0.27, 2.7], zenith: [0.15, 0.22, 0.48], horizon: [0.96, 0.60, 0.38], ground: [0.26, 0.22, 0.22], fog: 0.0013, exposure: 0.5, night: 0.4 },
    // Night.
    EnvSet { sun_el: 42.0, sun_az: 200.0, sun: [0.50, 0.60, 0.85, 0.20], zenith: [0.004, 0.008, 0.024], horizon: [0.018, 0.026, 0.055], ground: [0.02, 0.025, 0.04], fog: 0.0012, exposure: 0.8, night: 1.0 },
    // Overcast.
    EnvSet { sun_el: 62.0, sun_az: 160.0, sun: [0.92, 0.94, 0.97, 0.9], zenith: [0.42, 0.47, 0.54], horizon: [0.66, 0.70, 0.74], ground: [0.34, 0.35, 0.35], fog: 0.003, exposure: 0.5, night: 0.12 },
];

/// Parking spots on the apron for the five vehicles: (x, z, yaw).
const PARKING: [(f32, f32, f32); 5] = [
    (-9.0, 77.2, 0.0),
    (-13.6, 77.6, 0.0),
    (8.5, 76.4, 0.0),
    (27.5, 79.4, -90.0 * DEG),
    (-30.0, 79.4, 90.0 * DEG),
];
const SHOWROOM: (f32, f32, f32) = (0.0, 70.8, 118.0 * DEG);

pub struct Game {
    pub course: Course,
    pub specs: Vec<Spec>,
    // Static geometry.
    pub verts: Vec<Vertex>,
    pub indices: Vec<u32>,
    /// (first index, index count, base vertex, reserved) per mesh.
    pub mesh_table: Vec<u32>,
    // State.
    pub vehicles: Vec<Vehicle>,
    pub cabins: Vec<Cabin>,
    pub paint: Vec<[f32; 3]>,
    pub active: usize,
    pub mode: u8,
    pub run: Option<Run>,
    auto: Auto,
    pub demo: bool,
    pub lesson_id: i32,
    pub walker: Walker,
    pub on_foot: bool,
    pub input: Input,
    look: (f32, f32),
    pub cam_mode: u8,
    /// Fixed camera for screenshots: eye, target, vertical field of view in degrees.
    pub photo: Option<(V3, V3, f32)>,
    cam_yaw: f32,
    cam_orbit: (f32, f32),
    cam_idle: f32,
    cam_eye: V3,
    cam_init: bool,
    head: (f32, f32),
    pub time: f32,
    light_t: f32,
    pub env: u8,
    env_cur: [f32; 20],
    pub paused: bool,
    hit_pulse: f32,
    route_ver: u32,
    aspect: f32,
    // Outputs.
    pub globals: Vec<f32>,
    pub inst: Vec<f32>,
    pub draws: Vec<u32>,
    pub hud: [f32; HUD_F32],
    pub route: Vec<f32>,
    pub log: Vec<i32>,
    pub meta: String,
}

fn rot_x(a: f32) -> Quat {
    Quat::axis_angle(v3(1.0, 0.0, 0.0), a)
}

fn chevron_mesh() -> Mesh {
    let mut m = Mesh::new();
    let col = rgba(70, 205, 255, 255);
    let mt = mat(1.0, 0.0, 1.0, kind::GUIDE);
    let n = V3::UP;
    // Two arms meeting at the tip, pointing towards -Z.
    let (w, l, t) = (0.75, 0.5, 0.42);
    m.quad_n(v3(-w, 0.0, l), v3(-w, 0.0, l - t), v3(0.0, 0.0, -l), v3(0.0, 0.0, -l + t), n, col, mt);
    m.quad_n(v3(0.0, 0.0, -l + t), v3(0.0, 0.0, -l), v3(w, 0.0, l - t), v3(w, 0.0, l), n, col, mt);
    m
}

fn zone_mesh() -> Mesh {
    let mut m = Mesh::new();
    let mt = mat(1.0, 0.0, 1.0, kind::GUIDE);
    let n = V3::UP;
    m.quad_n(v3(-1.0, 0.0, 1.0), v3(1.0, 0.0, 1.0), v3(1.0, 0.0, -1.0), v3(-1.0, 0.0, -1.0), n, rgba(80, 255, 150, 120), mt);
    // Border strips.
    let e = 0.06;
    let c = rgba(120, 255, 170, 255);
    m.quad_n(v3(-1.0, 0.001, 1.0), v3(1.0, 0.001, 1.0), v3(1.0, 0.001, 1.0 - e), v3(-1.0, 0.001, 1.0 - e), n, c, mt);
    m.quad_n(v3(-1.0, 0.001, -1.0 + e), v3(1.0, 0.001, -1.0 + e), v3(1.0, 0.001, -1.0), v3(-1.0, 0.001, -1.0), n, c, mt);
    m.quad_n(v3(-1.0, 0.001, 1.0), v3(-1.0 + e, 0.001, 1.0), v3(-1.0 + e, 0.001, -1.0), v3(-1.0, 0.001, -1.0), n, c, mt);
    m.quad_n(v3(1.0 - e, 0.001, 1.0), v3(1.0, 0.001, 1.0), v3(1.0, 0.001, -1.0), v3(1.0 - e, 0.001, -1.0), n, c, mt);
    m
}

fn walker_meshes() -> [Mesh; 3] {
    let cloth = mat(0.85, 0.0, 0.0, kind::PLAIN);
    let skin = rgb(232, 190, 160);
    let mut torso = Mesh::new();
    torso.box_mm(v3(-0.2, 0.86, -0.11), v3(0.2, 1.42, 0.11), rgb(58, 110, 190), cloth);
    torso.box_mm(v3(-0.17, 0.8, -0.1), v3(0.17, 0.88, 0.1), rgb(40, 44, 58), cloth);
    torso.frustum(&M4::translate(v3(0.0, 1.42, 0.0)), 0.05, 0.05, 0.07, 8, skin, cloth, false);
    torso.ellipsoid(&M4::translate(v3(0.0, 1.6, 0.0)), v3(0.105, 0.125, 0.115), 10, 7, skin, cloth);
    torso.ellipsoid(&M4::translate(v3(0.0, 1.645, 0.012)), v3(0.112, 0.095, 0.122), 10, 6, rgb(38, 30, 26), cloth);
    let mut arm = Mesh::new();
    arm.box_mm(v3(-0.05, -0.3, -0.055), v3(0.05, 0.02, 0.055), rgb(58, 110, 190), cloth);
    arm.box_mm(v3(-0.042, -0.58, -0.045), v3(0.042, -0.3, 0.045), skin, cloth);
    let mut leg = Mesh::new();
    leg.box_mm(v3(-0.075, -0.78, -0.085), v3(0.075, 0.0, 0.085), rgb(40, 44, 58), cloth);
    leg.box_mm(v3(-0.08, -0.84, -0.17), v3(0.08, -0.76, 0.09), rgb(240, 240, 240), cloth);
    [torso, arm, leg]
}

impl Game {
    pub fn new() -> Game {
        let course = Course::build();
        let specs = specs();
        // --- Geometry.
        let mut meshes: Vec<Mesh> = Vec::new();
        meshes.push(build_world(&course));
        for s in &specs {
            let vm = build_vehicle(s);
            meshes.push(vm.body);
            meshes.push(vm.glass);
            meshes.push(vm.wheel);
            meshes.push(vm.steering);
        }
        meshes.push(chevron_mesh());
        meshes.push(zone_mesh());
        for m in walker_meshes() {
            meshes.push(m);
        }
        let mut verts = Vec::new();
        let mut indices = Vec::new();
        let mut mesh_table = Vec::new();
        for m in &meshes {
            mesh_table.extend_from_slice(&[indices.len() as u32, m.i.len() as u32, verts.len() as u32, 0]);
            verts.extend_from_slice(&m.v);
            indices.extend_from_slice(&m.i);
        }
        // --- Vehicles.
        let mut vehicles = Vec::new();
        let mut cabins = Vec::new();
        let mut paint = Vec::new();
        for (i, s) in specs.iter().enumerate() {
            let (x, z, yaw) = PARKING[i];
            vehicles.push(Vehicle::new(i, s, v2(x, z), yaw, &course));
            cabins.push(Cabin::new());
            paint.push(s.paint);
        }
        let mut g = Game {
            course,
            specs,
            verts,
            indices,
            mesh_table,
            vehicles,
            cabins,
            paint,
            active: 0,
            mode: MODE_MENU,
            run: None,
            auto: Auto::new(),
            demo: false,
            lesson_id: -1,
            walker: Walker { p: v2(0.0, 80.0), yaw: 0.0, speed: 0.0, phase: 0.0 },
            on_foot: false,
            input: Input::default(),
            look: (0.0, 0.0),
            cam_mode: CAM_CHASE,
            photo: None,
            cam_yaw: 0.0,
            cam_orbit: (0.0, 0.0),
            cam_idle: 9.0,
            cam_eye: v3(0.0, 5.0, 90.0),
            cam_init: false,
            head: (0.0, 0.0),
            time: 0.0,
            light_t: 0.0,
            env: 0,
            env_cur: [0.0; 20],
            paused: false,
            hit_pulse: 0.0,
            route_ver: 0,
            aspect: 16.0 / 9.0,
            globals: vec![0.0; GLOBALS_F32 * CAM_SLOTS],
            inst: Vec::with_capacity(INST_F32 * 256),
            draws: Vec::with_capacity(256),
            hud: [0.0; HUD_F32],
            route: Vec::new(),
            log: Vec::new(),
            meta: String::new(),
        };
        g.env_cur = Game::env_vec(0);
        g.meta = g.build_meta();
        g.to_menu();
        g.frame(0.0, 16.0 / 9.0);
        g
    }

    fn env_vec(i: usize) -> [f32; 20] {
        let e = &ENVS[i.min(3)];
        [
            e.sun_el, e.sun_az, e.sun[0], e.sun[1], e.sun[2], e.sun[3], e.zenith[0], e.zenith[1], e.zenith[2],
            e.horizon[0], e.horizon[1], e.horizon[2], e.ground[0], e.ground[1], e.ground[2], e.fog, e.exposure,
            e.night, 0.0, 0.0,
        ]
    }

    // -----------------------------------------------------------------------------------
    // Mode changes

    fn park_all(&mut self) {
        for i in 0..self.vehicles.len() {
            let (x, z, yaw) = PARKING[i];
            let spec = &self.specs[i];
            let mut v = Vehicle::new(i, spec, v2(x, z), yaw, &self.course);
            v.ctl.gear = Gear::P;
            v.ctl.pbrake = true;
            self.vehicles[i] = v;
            self.cabins[i] = Cabin::new();
        }
    }

    pub fn to_menu(&mut self) {
        self.park_all();
        self.mode = MODE_MENU;
        self.run = None;
        self.demo = false;
        self.lesson_id = -1;
        self.on_foot = false;
        self.route.clear();
        self.route_ver += 1;
        let a = self.active;
        let (x, z, yaw) = SHOWROOM;
        let spec = &self.specs[a];
        self.vehicles[a] = Vehicle::new(a, spec, v2(x, z), yaw, &self.course);
        self.cabins[a].lights = true;
        self.cam_init = false;
        self.cam_orbit = (0.0, 0.0);
    }

    pub fn select_vehicle(&mut self, idx: usize) {
        if idx < self.vehicles.len() {
            self.active = idx;
            if self.mode == MODE_MENU {
                self.to_menu();
            }
        }
    }

    pub fn set_paint(&mut self, r: f32, g: f32, b: f32) {
        self.paint[self.active] = [clamp(r, 0.0, 1.0), clamp(g, 0.0, 1.0), clamp(b, 0.0, 1.0)];
    }

    /// Start a lesson with the selected vehicle. Returns false when it is not offered.
    pub fn start_lesson(&mut self, id: usize, demo: bool) -> bool {
        let a = self.active;
        let Some(lesson) = build_lesson(id, &self.specs[a], &self.course) else {
            return false;
        };
        self.park_all();
        let spec = &self.specs[a];
        let mut v = Vehicle::new(a, spec, lesson.start, lesson.start_yaw, &self.course);
        let mut cabin = Cabin::new();
        if !lesson.cold {
            v.engine_on = true;
            cabin.belt = true;
        }
        self.vehicles[a] = v;
        self.cabins[a] = cabin;
        // Route for the minimap: legs separated by NaN pairs.
        self.route.clear();
        for leg in &lesson.legs {
            for (i, p) in leg.pts.iter().enumerate() {
                if i % 3 == 0 || i == leg.pts.len() - 1 {
                    self.route.push(p.x);
                    self.route.push(p.z);
                }
            }
            self.route.push(f32::NAN);
            self.route.push(if leg.reverse { 1.0 } else { 0.0 });
        }
        self.route_ver += 1;
        // Time the lights so that the first signal on the route is worth watching.
        self.light_t = if id == 6 { 4.0 } else { 0.0 };
        self.run = Some(Run::new(lesson));
        self.auto = Auto::new();
        self.demo = demo;
        self.lesson_id = id as i32;
        self.mode = MODE_LESSON;
        self.on_foot = false;
        self.cam_init = false;
        self.cam_orbit = (0.0, 0.0);
        self.log.clear();
        true
    }

    pub fn start_free(&mut self) {
        self.park_all();
        let a = self.active;
        let spec = &self.specs[a];
        self.vehicles[a] = Vehicle::new(a, spec, START, 90.0 * DEG, &self.course);
        self.run = None;
        self.demo = false;
        self.lesson_id = -1;
        self.mode = MODE_FREE;
        self.on_foot = false;
        self.route.clear();
        self.route_ver += 1;
        self.cam_init = false;
        self.cam_orbit = (0.0, 0.0);
    }

    pub fn set_env(&mut self, e: u8) {
        self.env = e.min(3);
        if self.env == 2 || self.env == 1 {
            let a = self.active;
            self.cabins[a].lights = true;
        }
    }

    pub fn look(&mut self, dx: f32, dy: f32) {
        self.look.0 += dx;
        self.look.1 += dy;
    }

    // -----------------------------------------------------------------------------------
    // Commands

    pub fn command(&mut self, c: u8, arg: i32) {
        if self.paused {
            return;
        }
        match c {
            cmd::CAMERA => {
                self.cam_mode = if arg >= 0 && arg < 3 { arg as u8 } else { (self.cam_mode + 1) % 3 };
                self.cam_orbit = (0.0, 0.0);
                self.head = (0.0, 0.0);
            }
            cmd::EXIT => self.toggle_foot(),
            // Only free driving has a "put me back" key; in a lesson it would restart the test
            // without a word, and the pause menu already offers that on purpose.
            cmd::RESET => {
                if self.mode == MODE_FREE {
                    self.reset();
                }
            }
            _ => {
                if self.on_foot || self.mode == MODE_MENU || self.mode == MODE_RESULT || self.demo {
                    return;
                }
                let a = self.active;
                let brake = self.input.brake;
                self.cabins[a].command(&mut self.vehicles[a], c, arg, brake);
            }
        }
    }

    fn reset(&mut self) {
        match self.mode {
            MODE_LESSON | MODE_RESULT => {
                if self.lesson_id >= 0 {
                    let (id, demo) = (self.lesson_id as usize, self.demo);
                    self.start_lesson(id, demo);
                }
            }
            MODE_FREE if !self.on_foot => {
                let a = self.active;
                let spec = &self.specs[a];
                let v = &self.vehicles[a];
                let (o, yaw) = (v.origin(spec), v.yaw());
                let ok = o.x.is_finite() && o.z.is_finite() && o.x.abs() < LOT_X1 && o.z > LOT_Z0 && o.z < LOT_Z1;
                let (o, yaw) = if ok { (o, yaw) } else { (START, 90.0 * DEG) };
                self.vehicles[a].place(spec, o, yaw, &self.course);
            }
            _ => {}
        }
    }

    /// Vehicle the walker could get into: index of the nearest one within reach.
    fn reachable(&self) -> Option<usize> {
        let mut best: Option<(usize, f32)> = None;
        for (i, v) in self.vehicles.iter().enumerate() {
            let fp = footprint(&self.specs[i], v.pos, v.rot);
            let d = obb_dist(&fp, self.walker.p);
            if d < 1.5 && best.map_or(true, |b| d < b.1) {
                best = Some((i, d));
            }
        }
        best.map(|b| b.0)
    }

    fn toggle_foot(&mut self) {
        if self.mode != MODE_FREE {
            return;
        }
        let a = self.active;
        if self.on_foot {
            if let Some(i) = self.reachable() {
                self.active = i;
                self.on_foot = false;
                self.cam_init = false;
                self.cam_orbit = (0.0, 0.0);
            }
        } else {
            let spec = &self.specs[a];
            let v = &mut self.vehicles[a];
            if v.speed.abs() > 0.5 {
                self.cabins[a].notice = 3;
                self.cabins[a].notice_age = 0.0;
                return;
            }
            // Leave the vehicle secured.
            v.ctl.gear = Gear::P;
            v.ctl.pbrake = true;
            v.ctl.throttle = 0.0;
            v.ctl.brake = 0.0;
            v.engine_on = false;
            self.cabins[a].signal = 0;
            let right = v.right().xz().norm();
            let o = v.design_point(spec, v3(0.0, 0.0, spec.eye.z)).xz();
            let side = spec.half_width() + 0.75;
            let yaw = v.yaw();
            let mut p = o + right * side;
            if self.blocked(p) {
                p = o - right * side;
            }
            self.walker = Walker { p, yaw, speed: 0.0, phase: 0.0 };
            self.on_foot = true;
            self.cam_yaw = yaw;
            self.cam_init = false;
            self.cam_orbit = (0.0, 0.0);
        }
    }

    fn blocked(&self, p: V2) -> bool {
        self.course.obbs.iter().any(|o| obb_dist(o, p) < 0.35)
            || self.course.circles.iter().any(|c| c.p.dist(p) < c.r + 0.35)
            || self
                .vehicles
                .iter()
                .enumerate()
                .any(|(i, v)| i != self.active && obb_dist(&footprint(&self.specs[i], v.pos, v.rot), p) < 0.35)
    }

    // -----------------------------------------------------------------------------------
    // Simulation

    pub fn frame(&mut self, dt: f32, aspect: f32) {
        let dt = if dt.is_finite() { clamp(dt, 0.0, 0.1) } else { 0.0 };
        self.aspect = if aspect.is_finite() { clamp(aspect, 0.3, 4.0) } else { 16.0 / 9.0 };
        if !self.paused && dt > 0.0 {
            self.time += dt;
            self.light_t += dt;
            self.simulate(dt);
        }
        // Environment blend.
        let target = Game::env_vec(self.env as usize);
        let k = if dt > 0.0 { damp(2.2, dt) } else { 1.0 };
        for i in 0..20 {
            if i == 1 {
                self.env_cur[1] += wrap_angle((target[1] - self.env_cur[1]) * DEG) / DEG * k;
            } else {
                self.env_cur[i] += (target[i] - self.env_cur[i]) * k;
            }
        }
        self.update_camera(dt);
        self.build_draws();
        self.fill_hud();
        self.look = (0.0, 0.0);
    }

    fn simulate(&mut self, dt: f32) {
        let a = self.active;
        let lights = light_state(self.light_t);
        self.hit_pulse = (self.hit_pulse - dt * 4.0).max(0.0);
        // Other vehicles are obstacles.
        let mut extra: Vec<Obb> = Vec::new();
        for (i, v) in self.vehicles.iter().enumerate() {
            if i != a {
                extra.push(footprint(&self.specs[i], v.pos, v.rot));
            }
        }
        match self.mode {
            MODE_LESSON | MODE_FREE => {
                if self.on_foot {
                    extra.push(footprint(&self.specs[a], self.vehicles[a].pos, self.vehicles[a].rot));
                    self.walk(dt, &extra);
                    return;
                }
                // Controls: the demonstration driver or the player.
                let mut ctl = (-self.input.steer, self.input.throttle, self.input.brake);
                if self.demo {
                    if let Some(run) = &self.run {
                        let spec = &self.specs[a];
                        let env = Env {
                            veh: &self.vehicles[a],
                            spec,
                            belt: self.cabins[a].belt,
                            signal: self.cabins[a].signal,
                            lights,
                            hits: &[],
                        };
                        let out = self.auto.drive(run, &env, dt);
                        ctl = (out.steer, out.throttle, out.brake);
                        if out.cmd != 0 {
                            self.cabins[a].command(&mut self.vehicles[a], out.cmd, out.arg, out.brake);
                        }
                    }
                }
                let spec = &self.specs[a];
                let v = &mut self.vehicles[a];
                v.ctl.steer = clamp(ctl.0, -1.0, 1.0);
                v.ctl.throttle = clamp(ctl.1, 0.0, 1.0);
                v.ctl.brake = clamp(ctl.2, 0.0, 1.0);
                // Two physics steps for long frames keep the integration stable.
                let n = if dt > 1.0 / 45.0 { 2 } else { 1 };
                for _ in 0..n {
                    v.step(spec, &self.course, &extra, dt / n as f32);
                }
                self.cabins[a].update(v, spec, dt);
                let hits = std::mem::take(&mut v.hits);
                for h in &hits {
                    self.hit_pulse = self.hit_pulse.max(clamp(h.speed / 4.0, 0.2, 1.0));
                }
                if let Some(run) = &mut self.run {
                    let env = Env {
                        veh: &self.vehicles[a],
                        spec,
                        belt: self.cabins[a].belt,
                        signal: self.cabins[a].signal,
                        lights,
                        hits: &hits,
                    };
                    run.update(&env, dt);
                    if run.done || run.failed {
                        self.log.clear();
                        for (e, p) in &run.log {
                            self.log.push(*e as i32);
                            self.log.push(*p);
                        }
                        self.mode = MODE_RESULT;
                        let v = &mut self.vehicles[a];
                        v.ctl.throttle = 0.0;
                        v.ctl.brake = 1.0;
                    }
                } else if self.vehicles[a].is_upset() {
                    self.reset();
                }
            }
            MODE_RESULT => {
                // Let the vehicle come to rest.
                let spec = &self.specs[a];
                let v = &mut self.vehicles[a];
                v.ctl.throttle = 0.0;
                v.ctl.brake = 1.0;
                v.ctl.steer = 0.0;
                v.step(spec, &self.course, &extra, dt);
                v.hits.clear();
                self.cabins[a].update(v, spec, dt);
            }
            _ => {
                let spec = &self.specs[a];
                let v = &mut self.vehicles[a];
                v.step(spec, &self.course, &extra, dt);
                v.hits.clear();
            }
        }
    }

    fn walk(&mut self, dt: f32, obstacles: &[Obb]) {
        let w = &mut self.walker;
        let f = clamp(self.input.walk_f, -1.0, 1.0);
        let s = clamp(self.input.walk_s, -1.0, 1.0);
        let mag = (f * f + s * s).sqrt().min(1.0);
        if mag > 0.05 {
            // Move relative to the camera heading.
            let fwd = V2::from_yaw(self.cam_yaw);
            let dir = (fwd * f - fwd.left() * s).norm();
            let top = if self.input.run > 0.5 { 5.2 } else { 1.9 };
            w.speed += (top * mag - w.speed) * damp(8.0, dt);
            w.yaw += wrap_angle(dir.yaw() - w.yaw) * damp(10.0, dt);
            w.p = w.p + dir * (w.speed * dt);
        } else {
            w.speed += (0.0 - w.speed) * damp(10.0, dt);
        }
        w.phase += w.speed * dt * 3.6;
        // Collisions (two passes to settle corners).
        let r = 0.3;
        for _ in 0..2 {
            for c in &self.course.circles {
                let d = w.p - c.p;
                let l = d.len();
                if l < c.r + r && l > 1e-4 {
                    w.p = c.p + d * ((c.r + r) / l);
                }
            }
            for o in self.course.obbs.iter().chain(obstacles.iter()) {
                let (q, inside) = obb_closest(o, w.p);
                let d = w.p - q;
                let l = d.len();
                if inside {
                    w.p = q;
                } else if l < r && l > 1e-4 {
                    w.p = q + d * (r / l);
                }
            }
        }
        w.p.x = clamp(w.p.x, LOT_X0 + 0.6, LOT_X1 - 0.6);
        w.p.z = clamp(w.p.z, LOT_Z0 + 0.6, LOT_Z1 - 0.6);
    }

    // -----------------------------------------------------------------------------------
    // Cameras

    fn sun_dir(&self) -> V3 {
        let el = self.env_cur[0] * DEG;
        let az = self.env_cur[1] * DEG;
        v3(az.sin() * el.cos(), el.sin(), az.cos() * el.cos()).norm()
    }

    fn write_globals(&mut self, slot: usize, view: &M4, proj: &M4, eye: V3, shadow_vp: &M4, flip: f32) {
        let vp = proj.mul(view);
        let inv = vp.inverse();
        let o = slot * GLOBALS_F32;
        let e = self.env_cur;
        let sun = self.sun_dir();
        let a = self.active;
        let spec = &self.specs[a];
        let v = &self.vehicles[a];
        let g = &mut self.globals[o..o + GLOBALS_F32];
        g[0..16].copy_from_slice(&vp.0);
        g[16..32].copy_from_slice(&inv.0);
        g[32..48].copy_from_slice(&shadow_vp.0);
        g[48..52].copy_from_slice(&[eye.x, eye.y, eye.z, self.time]);
        g[52..56].copy_from_slice(&[sun.x, sun.y, sun.z, e[17]]);
        g[56..60].copy_from_slice(&[e[2], e[3], e[4], e[5]]);
        g[60..64].copy_from_slice(&[e[6], e[7], e[8], e[16]]);
        g[64..68].copy_from_slice(&[e[9], e[10], e[11], e[15]]);
        g[68..72].copy_from_slice(&[e[12], e[13], e[14], flip]);
        // Headlights of the active vehicle.
        let on = if self.cabins[a].lights && !self.on_foot && self.mode != MODE_MENU || self.cabins[a].lights && self.mode == MODE_MENU { 1.0 } else { 0.0 };
        let hw = spec.half_width() - 0.28;
        let hy = if spec.class == Class::Large { 0.95 } else { 0.66 };
        let p0 = v.design_point(spec, v3(-hw, hy, spec.front + 0.05));
        let p1 = v.design_point(spec, v3(hw, hy, spec.front + 0.05));
        let d = (v.forward() + v3(0.0, -0.09, 0.0)).norm();
        g[72..76].copy_from_slice(&[p0.x, p0.y, p0.z, on]);
        g[76..80].copy_from_slice(&[p1.x, p1.y, p1.z, 46.0]);
        g[80..84].copy_from_slice(&[d.x, d.y, d.z, (24.0 * DEG).cos()]);
        g[84..88].copy_from_slice(&[self.aspect, 0.0, 0.0, 0.0]);
        g[88..92].copy_from_slice(&[e[9], e[10], e[11], 0.0]);
    }

    fn update_camera(&mut self, dt: f32) {
        let a = self.active;
        let (len, height, eye_d, mirrors, class) = {
            let s = &self.specs[a];
            (s.len, s.height, s.eye, s.mirrors, s.class)
        };
        let (vpos, vrot, vyaw, vspeed, steer) = {
            let v = &self.vehicles[a];
            (v.pos, v.rot, v.yaw(), v.speed, v.steer_angle / self.specs[a].max_steer)
        };
        let k = |rate: f32| if dt > 0.0 { damp(rate, dt) } else { 1.0 };
        self.cam_idle += dt;
        if self.look.0 != 0.0 || self.look.1 != 0.0 {
            self.cam_idle = 0.0;
        }
        let mut near = 0.3;
        let fov;
        let (eye, target, up);
        let menu = self.mode == MODE_MENU || self.mode == MODE_RESULT;
        if menu {
            // Slow orbit around the vehicle.
            self.cam_orbit.0 += self.look.0 + dt * if self.cam_idle > 2.5 { 0.14 } else { 0.0 };
            self.cam_orbit.1 = clamp(self.cam_orbit.1 + self.look.1, -0.12, 0.9);
            let yaw = vyaw + 2.35 + self.cam_orbit.0;
            let pitch = 0.2 + self.cam_orbit.1;
            let dist = len * 1.05 + 5.0;
            let tgt = vpos + v3(0.0, height * 0.18, 0.0);
            let back = V2::from_yaw(yaw);
            let e = tgt - back.v3(0.0) * (dist * pitch.cos()) + v3(0.0, dist * pitch.sin() + 0.5, 0.0);
            fov = 42.0 * DEG;
            // The menu panels cover the left and the bottom right of the screen: frame the
            // vehicle in the free area by sliding the camera sideways and down.
            let mut off = V3::ZERO;
            if self.mode == MODE_MENU && self.aspect > 1.25 {
                let fwd = (tgt - e).norm();
                let right = fwd.cross(V3::UP).norm();
                let half_h = (fov * 0.5).tan() * dist;
                off = right * (-0.4 * half_h * self.aspect.min(2.4)) + right.cross(fwd) * (-0.3 * half_h);
            }
            eye = e + off;
            target = tgt + off;
            up = V3::UP;
            self.cam_yaw = yaw;
        } else if self.on_foot {
            self.cam_yaw = wrap_angle(self.cam_yaw - self.look.0);
            self.cam_orbit.1 = clamp(self.cam_orbit.1 + self.look.1, -0.35, 1.1);
            let w = &self.walker;
            let h = self.course.height(w.p);
            let tgt = w.p.v3(h + 1.55);
            let pitch = 0.22 + self.cam_orbit.1;
            let dist = 4.4;
            let f = V2::from_yaw(self.cam_yaw);
            eye = tgt - f.v3(0.0) * (dist * pitch.cos()) + v3(0.0, dist * pitch.sin(), 0.0);
            target = tgt + f.v3(0.0) * 1.5;
            up = V3::UP;
            fov = 60.0 * DEG;
        } else {
            match self.cam_mode {
                CAM_COCKPIT => {
                    // Head look with a gentle glance into the turn.
                    self.head.0 = clamp(self.head.0 - self.look.0, -2.2, 2.2);
                    self.head.1 = clamp(self.head.1 - self.look.1, -0.6, 0.5);
                    if self.cam_idle > 1.6 {
                        let kk = k(3.0);
                        self.head.0 += (0.0 - self.head.0) * kk;
                        self.head.1 += (0.0 - self.head.1) * kk;
                    }
                    let glance = steer * 0.16;
                    let down = if class == Class::Large { 0.13 } else { 0.035 };
                    let q = vrot.mul(Quat::from_yaw(self.head.0 + glance)).mul(rot_x(self.head.1 - down));
                    let com = self.specs[a].com;
                    let e = vpos + vrot.rot(eye_d - com);
                    eye = e;
                    target = e + q.rot(v3(0.0, 0.0, -1.0));
                    up = vrot.rot(V3::UP);
                    fov = 66.0 * DEG;
                    near = 0.09;
                    self.cam_yaw = vyaw;
                }
                CAM_TOP => {
                    let hgt = 20.0 + len * 1.6 + vspeed.abs() * 0.8;
                    self.cam_yaw += wrap_angle(vyaw - self.cam_yaw) * k(3.0);
                    let f = V2::from_yaw(self.cam_yaw);
                    let tgt = vpos + f.v3(0.0) * (2.0 + vspeed * 0.6);
                    eye = tgt + v3(0.0, hgt, 0.0);
                    target = tgt;
                    up = f.v3(0.0);
                    fov = 48.0 * DEG;
                    near = 1.0;
                }
                _ => {
                    // Chase camera: follows the heading with a spring, user orbit decays.
                    self.cam_orbit.0 = wrap_angle(self.cam_orbit.0 - self.look.0);
                    self.cam_orbit.1 = clamp(self.cam_orbit.1 + self.look.1, -0.2, 0.9);
                    if self.cam_idle > 2.2 && vspeed.abs() > 0.8 {
                        let kk = k(2.2);
                        self.cam_orbit.0 += (0.0 - self.cam_orbit.0) * kk;
                        self.cam_orbit.1 += (0.0 - self.cam_orbit.1) * kk;
                    }
                    if !self.cam_init {
                        self.cam_yaw = vyaw;
                    }
                    self.cam_yaw += wrap_angle(vyaw - self.cam_yaw) * k(4.2);
                    let yaw = self.cam_yaw + self.cam_orbit.0;
                    let pitch = 0.2 + self.cam_orbit.1 + if vspeed < -0.3 { 0.12 } else { 0.0 };
                    let dist = len * 0.8 + 3.9 + vspeed.abs() * 0.07;
                    let tgt = vpos + v3(0.0, height * 0.42 + 0.2, 0.0);
                    let f = V2::from_yaw(yaw);
                    let want = tgt - f.v3(0.0) * (dist * pitch.cos()) + v3(0.0, dist * pitch.sin() + 0.35, 0.0);
                    eye = want;
                    target = tgt + f.v3(0.0) * (len * 0.25) + v3(0.0, 0.25, 0.0);
                    up = V3::UP;
                    fov = (54.0 + clamp(vspeed.abs() * 0.5, 0.0, 9.0)) * DEG;
                }
            }
        }
        // Keep the camera above the ground and smooth its position.
        let (mut eye, mut target, mut up, mut fov) = (eye, target, up, fov);
        let cockpit = !menu && !self.on_foot && self.cam_mode == CAM_COCKPIT && self.photo.is_none();
        if let Some((pe, pt, pf)) = self.photo {
            eye = pe;
            target = pt;
            fov = pf * DEG;
            near = 0.3;
            let d = (pt - pe).norm();
            up = if d.y.abs() > 0.98 { v3(0.0, 0.0, -1.0) } else { V3::UP };
            self.cam_init = false;
        } else if !cockpit {
            let gh = self.course.height(eye.xz());
            if eye.y < gh + 0.45 {
                eye.y = gh + 0.45;
            }
            if self.cam_init && self.cam_mode != CAM_TOP {
                let kk = k(14.0);
                eye = self.cam_eye.lerp(eye, kk);
            }
        }
        self.cam_eye = eye;
        self.cam_init = true;

        // Shadow camera: orthographic box around the point of interest, snapped to texels.
        let sun = self.sun_dir();
        let focus = if cockpit || self.cam_mode == CAM_TOP && !menu && !self.on_foot {
            vpos
        } else {
            let d = (target - eye).norm();
            eye + d * 14.0
        };
        let half = if self.cam_mode == CAM_TOP && !menu && !self.on_foot { 60.0 } else { 44.0 };
        let lv0 = M4::look_at(v3(0.0, 0.0, 0.0) + sun * 150.0, V3::ZERO, V3::UP);
        let fl = lv0.point(v3(focus.x, 0.0, focus.z));
        let texel = 2.0 * half / 2048.0;
        let sx = (fl.x / texel).round() * texel;
        let sy = (fl.y / texel).round() * texel;
        let lp = M4::ortho(sx - half, sx + half, sy - half, sy + half, 20.0, 320.0);
        let shadow_vp = lp.mul(&lv0);

        let view = M4::look_at(eye, target, up);
        let proj = M4::perspective_rev(fov, self.aspect, near);
        self.write_globals(0, &view, &proj, eye, &shadow_vp, 0.0);

        // Mirror cameras (centre, left, right) for the cockpit view.
        let com = self.specs[a].com;
        for (i, m) in mirrors.iter().enumerate() {
            let p = vpos + vrot.rot(*m - com);
            let (yaw_off, fovm, asp) = match i {
                0 => (0.0, if class == Class::Large { 62.0 } else { 15.0 }, if class == Class::Large { 2.0 } else { 4.0 }),
                1 => (-0.2, 25.0, 2.0),
                _ => (0.2, 25.0, 2.0),
            };
            let pitch = if i == 0 && class == Class::Large { -0.5 } else { -0.03 };
            let q = vrot.mul(Quat::from_yaw(PI + yaw_off)).mul(rot_x(pitch));
            let t = p + q.rot(v3(0.0, 0.0, -1.0));
            let mv = M4::look_at(p, t, V3::UP);
            let mp = M4::perspective_rev(fovm * DEG, asp, 0.25);
            self.write_globals(1 + i, &mv, &mp, p, &shadow_vp, 1.0);
        }
        // Shadow slot.
        let ident = M4::IDENT;
        let leye = eye + sun * 150.0;
        self.write_globals(4, &shadow_vp, &ident, leye, &shadow_vp, 0.0);
    }

    // -----------------------------------------------------------------------------------
    // Draw list

    fn push_inst(&mut self, m: &M4, tint: [f32; 4], la: [f32; 4], lb: [f32; 4]) -> u32 {
        let i = (self.inst.len() / INST_F32) as u32;
        self.inst.extend_from_slice(&m.0);
        self.inst.extend_from_slice(&tint);
        self.inst.extend_from_slice(&la);
        self.inst.extend_from_slice(&lb);
        i
    }

    fn draw(&mut self, mesh: u32, first: u32, count: u32, flags: u32) {
        self.draws.extend_from_slice(&[mesh, first, count, flags]);
    }

    fn build_draws(&mut self) {
        self.inst.clear();
        self.draws.clear();
        let white = [1.0, 1.0, 1.0, 1.0];
        let zero = [0.0; 4];
        // --- World with signal lamps.
        let l = light_state(self.light_t);
        let lamp = |g: u8, c: u8| if g == c { 1.0 } else { 0.0 };
        let la = [lamp(l[0], 2), lamp(l[0], 1), lamp(l[0], 0), lamp(l[1], 2)];
        let lb = [lamp(l[1], 1), lamp(l[1], 0), 0.0, 0.0];
        let i = self.push_inst(&M4::IDENT, white, la, lb);
        self.draw(MESH_WORLD, i, 1, ALL);

        // --- Vehicles.
        let cockpit = self.cam_mode == CAM_COCKPIT && !self.on_foot && (self.mode == MODE_LESSON || self.mode == MODE_FREE);
        for vi in 0..self.vehicles.len() {
            let (body, la, lb, wheels, steer_m, tint) = {
                let v = &self.vehicles[vi];
                let spec = &self.specs[vi];
                let cab = &self.cabins[vi];
                let body = M4::from_rt(v.rot, v.pos);
                let active = vi == self.active;
                let blink = if cab.blink_on() { 1.0 } else { 0.0 };
                let tl = if cab.signal == 1 || cab.hazard { blink } else { 0.0 };
                let tr = if cab.signal == -1 || cab.hazard { blink } else { 0.0 };
                let braking = v.ctl.brake > 0.05 && active;
                let brake = if braking { 1.0 } else if cab.lights { 0.22 } else { 0.0 };
                let head = if cab.lights { 1.0 } else { 0.0 };
                let rev = if v.ctl.gear == Gear::R && v.engine_on { 1.0 } else { 0.0 };
                let dash = if v.engine_on { 1.0 } else { 0.0 };
                let la = [brake, tl, tr, head];
                let lb = [rev, 0.0, dash, 0.0];
                let mut wheels: Vec<M4> = Vec::new();
                for w in &v.wheels {
                    let ax = &spec.axles[w.axle];
                    let centre = w.attach + v3(0.0, w.d, 0.0);
                    let n = if ax.dual { 2 } else { 1 };
                    for k in 0..n {
                        let off = v3(-w.side * k as f32 * (spec.wheel_w + 0.03), 0.0, 0.0);
                        let q = if w.side > 0.0 {
                            Quat::from_yaw(w.steer).mul(rot_x(-w.spin))
                        } else {
                            Quat::from_yaw(w.steer + PI).mul(rot_x(w.spin))
                        };
                        wheels.push(body.mul(&M4::from_rt(q, centre + off)));
                    }
                }
                // Local +Y of the wheel mesh points at the driver; a left turn is counter-clockwise.
                let ang = v.steer_angle / spec.max_steer * spec.wheel_lock;
                let sq = rot_x(PI * 0.5 - spec.steer_tilt).mul(Quat::axis_angle(V3::UP, ang));
                let steer_m = body.mul(&M4::from_rt(sq, spec.steer_pos - spec.com));
                let p = self.paint[vi];
                (body, la, lb, wheels, steer_m, [p[0], p[1], p[2], 1.0])
            };
            let base = MESH_VEH + vi as u32 * 4;
            let own = vi == self.active && cockpit;
            let i = self.push_inst(&body, tint, la, lb);
            let body_pass = if own { PASS_MAIN | PASS_SHADOW } else { ALL };
            self.draw(base, i, 1, body_pass | TWO_SIDED);
            self.draw(base + 1, i, 1, if own { PASS_MAIN } else { PASS_MAIN | PASS_MIRROR } | BLEND);
            let first = (self.inst.len() / INST_F32) as u32;
            for w in &wheels {
                self.push_inst(w, white, zero, zero);
            }
            self.draw(base + 2, first, wheels.len() as u32, ALL);
            let i = self.push_inst(&steer_m, white, zero, zero);
            self.draw(base + 3, i, 1, PASS_MAIN);
        }

        // --- Walker.
        if self.on_foot {
            let w = &self.walker;
            let h = self.course.height(w.p);
            let q = Quat::from_yaw(w.yaw);
            let root = M4::from_rt(q, w.p.v3(h + 0.02));
            let swing = (w.phase).sin() * clamp(w.speed / 1.9, 0.0, 1.4) * 0.55;
            let bob = (w.phase * 2.0).cos().abs() * 0.02 * clamp(w.speed, 0.0, 1.0);
            let torso = root.mul(&M4::translate(v3(0.0, bob, 0.0)));
            let parts: [(u32, V3, f32); 4] = [
                (MESH_ARM, v3(-0.25, 1.4, 0.0), swing),
                (MESH_ARM, v3(0.25, 1.4, 0.0), -swing),
                (MESH_LEG, v3(-0.1, 0.84, 0.0), -swing),
                (MESH_LEG, v3(0.1, 0.84, 0.0), swing),
            ];
            let i = self.push_inst(&torso, white, zero, zero);
            self.draw(MESH_TORSO, i, 1, ALL);
            for (mesh, off, ang) in parts {
                let m = torso.mul(&M4::from_rt(rot_x(ang), off));
                let i = self.push_inst(&m, white, zero, zero);
                self.draw(mesh, i, 1, ALL);
            }
        }

        // --- Route guide and stop zone.
        if self.mode == MODE_LESSON {
            let mut items: Vec<(u32, M4, [f32; 4])> = Vec::new();
            if let Some(run) = &self.run {
                if let Some(st) = run.current() {
                    let leg = &run.lesson.legs[st.leg];
                    let driving = matches!(st.goal, Goal::Reach(_) | Goal::StopZone(..));
                    if driving && st.leg == run.leg {
                        let spec = &self.specs[self.active];
                        let ahead = spec.rear_z - spec.front + 2.0;
                        let end = match st.goal {
                            Goal::StopZone(a, b) => (a + b) * 0.5 + if leg.reverse { 0.0 } else { -(spec.rear_z - spec.front) },
                            _ => leg.len(),
                        };
                        let spacing = if leg.reverse { 2.0 } else { 4.5 };
                        let start = if leg.reverse { run.s + 1.0 } else { run.s + ahead };
                        let phase = (self.time * 1.6) % 1.0;
                        let first = ((start / spacing).floor() + 1.0) * spacing;
                        for n in 0..12 {
                            let s = first + n as f32 * spacing;
                            if s > end.min(leg.len()) {
                                break;
                            }
                            let (p, d) = leg.at(s);
                            let h = self.course.height(p);
                            let nrm = self.course.normal(p);
                            let fwd = (d.v3(0.0) - nrm * d.v3(0.0).dot(nrm)).norm();
                            let right = fwd.cross(nrm).norm();
                            let m = M4::from_basis(right, nrm, -fwd, p.v3(h + 0.05));
                            let fade = 1.0 - n as f32 / 12.0;
                            let pulse = 0.55 + 0.45 * ((n as f32 * 0.35 - phase * TAU).sin() * 0.5 + 0.5);
                            let col = if leg.reverse { [1.0, 0.62, 0.2, 0.85 * fade * pulse] } else { [1.0, 1.0, 1.0, 0.85 * fade * pulse] };
                            items.push((MESH_CHEVRON, m, col));
                        }
                    }
                    if let Some((p, d, half, reverse)) = run.zone_marker() {
                        let spec = &self.specs[self.active];
                        let f = spec.rear_z - spec.front;
                        // Forward legs: a box for the front bumper. Reverse legs: the body outline.
                        let (centre, hl) = if reverse {
                            (p + d * (-(f - spec.len * 0.5)), spec.len * 0.5 + half)
                        } else {
                            (p, half)
                        };
                        let h = self.course.height(centre);
                        let nrm = self.course.normal(centre);
                        let fwd = (d.v3(0.0) - nrm * d.v3(0.0).dot(nrm)).norm();
                        let right = fwd.cross(nrm).norm();
                        let hw = spec.half_width() + 0.25;
                        let m = M4::from_basis(right * hw, nrm, fwd * -hl, centre.v3(h + 0.04));
                        let pulse = 0.7 + 0.3 * (self.time * 3.0).sin();
                        items.push((MESH_ZONE, m, [1.0, 1.0, 1.0, pulse]));
                    }
                }
            }
            for (mesh, m, tint) in items {
                let i = self.push_inst(&m, tint, zero, zero);
                self.draw(mesh, i, 1, PASS_MAIN | BLEND | GUIDE);
            }
        }
    }

    // -----------------------------------------------------------------------------------
    // HUD

    fn fill_hud(&mut self) {
        let a = self.active;
        let v = &self.vehicles[a];
        let spec = &self.specs[a];
        let cab = &self.cabins[a];
        let b = |x: bool| if x { 1.0 } else { 0.0 };
        let mut h = [0.0f32; HUD_F32];
        h[hud::MODE] = self.mode as f32;
        h[hud::SPEED] = v.speed.abs() * 3.6;
        h[hud::RPM] = v.rpm;
        h[hud::MAX_RPM] = spec.max_rpm;
        h[hud::GEAR] = v.ctl.gear as u8 as f32;
        h[hud::ENGINE] = b(v.engine_on);
        h[hud::PBRAKE] = b(v.ctl.pbrake);
        h[hud::SIGNAL] = cab.signal as f32;
        h[hud::HAZARD] = b(cab.hazard);
        h[hud::BLINK] = b((cab.signal != 0 || cab.hazard) && cab.blink_on());
        h[hud::BELT] = b(cab.belt);
        h[hud::LIGHTS] = b(cab.lights);
        h[hud::STEER] = v.steer_angle / spec.max_steer;
        h[hud::THROTTLE] = v.ctl.throttle;
        h[hud::BRAKE] = v.ctl.brake;
        h[hud::NOTICE] = cab.notice as f32;
        h[hud::NOTICE_AGE] = cab.notice_age;
        h[hud::LESSON] = self.lesson_id as f32;
        h[hud::CAM] = self.cam_mode as f32;
        h[hud::ON_FOOT] = b(self.on_foot);
        h[hud::DEMO] = b(self.demo);
        let l = light_state(self.light_t);
        h[hud::LIGHT0] = l[0] as f32;
        h[hud::LIGHT1] = l[1] as f32;
        h[hud::ROUTE_VER] = self.route_ver as f32;
        h[hud::VEHICLE] = a as f32;
        h[hud::EV_MODE] = b(v.ev_mode);
        h[hud::SKID] = v.skid;
        h[hud::LOAD] = if v.engine_on { v.ctl.throttle } else { 0.0 };
        h[hud::HIT] = self.hit_pulse;
        h[hud::HORN] = b(cab.horn > 0.0);
        h[hud::NIGHT] = self.env_cur[17];
        h[hud::ENV] = self.env as f32;
        h[hud::ACCEL] = v.accel / 9.81;
        let cockpit = self.cam_mode == CAM_COCKPIT && !self.on_foot && (self.mode == MODE_LESSON || self.mode == MODE_FREE);
        h[hud::MIRRORS] = b(cockpit);
        h[hud::MIRROR_KIND] = b(spec.class == Class::Large);
        let mut surf = 0.0f32;
        for w in &v.wheels {
            if w.contact {
                surf = surf.max(match w.surf {
                    Surf::Road => 0.0,
                    Surf::Curb => 1.0,
                    _ => 2.0,
                });
            }
        }
        h[hud::SURFACE] = surf;
        if self.on_foot {
            h[hud::X] = self.walker.p.x;
            h[hud::Z] = self.walker.p.z;
            h[hud::YAW] = self.walker.yaw;
            h[hud::CAN_ENTER] = self.reachable().map_or(0.0, |i| i as f32 + 1.0);
        } else {
            let o = v.origin(spec);
            h[hud::X] = o.x;
            h[hud::Z] = o.z;
            h[hud::YAW] = v.yaw();
            h[hud::CAN_EXIT] = b(self.mode == MODE_FREE && v.speed.abs() < 0.5);
        }
        if let Some(run) = &self.run {
            h[hud::SCORE] = run.score as f32;
            h[hud::STEP] = run.step as f32;
            h[hud::STEPS] = run.lesson.steps.len() as f32;
            h[hud::EVENT] = run.last_ev as f32;
            h[hud::EVENT_AGE] = run.ev_age;
            h[hud::DONE] = b(run.done);
            h[hud::FAILED] = b(run.failed);
            h[hud::PASSED] = b(run.passed());
            h[hud::TIME] = run.time;
            h[hud::DIST] = run.dist_to_goal(spec);
            h[hud::OFFROUTE] = b(run.offroute);
            h[hud::FAIL_EV] = run.fail_ev as f32;
            h[hud::STEP_AGE] = run.step_age;
        }
        h[hud::LOG_LEN] = (self.log.len() / 2) as f32;
        self.hud = h;
    }

    // -----------------------------------------------------------------------------------
    // Static description for the front end

    fn build_meta(&self) -> String {
        let mut s = String::from("{");
        s.push_str("\"vehicles\":[");
        for (i, v) in self.specs.iter().enumerate() {
            if i > 0 {
                s.push(',');
            }
            s.push_str(&format!(
                "{{\"key\":\"{}\",\"large\":{},\"len\":{:.2},\"width\":{:.2},\"height\":{:.2},\"mass\":{:.0},\"turn\":{:.1},\"seats\":{},\"hybrid\":{},\"power\":{:.0},\"paint\":[{:.3},{:.3},{:.3}]}}",
                v.key,
                v.class == Class::Large,
                v.len,
                v.width,
                v.height,
                v.mass,
                v.turn_radius(),
                v.seats,
                v.hybrid,
                v.power / 1000.0,
                v.paint[0],
                v.paint[1],
                v.paint[2]
            ));
        }
        s.push_str("],\"lessons\":[");
        let car = self.specs.iter().position(|v| v.class == Class::Car).unwrap_or(0);
        let large = self.specs.iter().position(|v| v.class == Class::Large).unwrap_or(0);
        for (id, key) in LESSON_KEYS.iter().enumerate() {
            if id > 0 {
                s.push(',');
            }
            let steps = |si: usize| -> String {
                match build_lesson(id, &self.specs[si], &self.course) {
                    Some(l) => {
                        let keys: Vec<String> = l.steps.iter().map(|st| format!("\"{}\"", st.key)).collect();
                        format!("[{}]", keys.join(","))
                    }
                    None => "null".to_string(),
                }
            };
            s.push_str(&format!("{{\"key\":\"{}\",\"car\":{},\"large\":{}}}", key, steps(car), steps(large)));
        }
        s.push_str("],\"events\":[");
        for (i, (k, p, f)) in EVENTS.iter().enumerate() {
            if i > 0 {
                s.push(',');
            }
            s.push_str(&format!("{{\"key\":\"{}\",\"points\":{},\"fatal\":{}}}", k, p, f));
        }
        s.push_str("],\"notices\":[");
        s.push_str(&NOTICES.iter().map(|n| format!("\"{}\"", n)).collect::<Vec<_>>().join(","));
        s.push_str(&format!("],\"pass\":{},\"atlasGrid\":{},\"atlas\":[", PASS_SCORE, ATLAS_GRID));
        s.push_str(&ATLAS.iter().map(|c| format!("[{},{},{},{}]", c.0, c.1, c.2, c.3)).collect::<Vec<_>>().join(","));
        s.push_str(&format!("],\"map\":{{\"bounds\":[{},{},{},{}],\"roads\":[", LOT_X0, LOT_Z0, LOT_X1, LOT_Z1));
        for (i, r) in self.course.roads.iter().enumerate() {
            if i > 0 {
                s.push(',');
            }
            let step = if r.pts.len() > 60 { 2 } else { 1 };
            let mut pts: Vec<String> = Vec::new();
            for (k, p) in r.pts.iter().enumerate() {
                if k % step == 0 || k == r.pts.len() - 1 {
                    pts.push(format!("{:.1},{:.1}", p.x, p.z));
                }
            }
            s.push_str(&format!("{{\"hw\":{},\"closed\":{},\"pts\":[{}]}}", r.hw, r.closed, pts.join(",")));
        }
        s.push_str("],\"rects\":[");
        let mut first = true;
        for r in &self.course.rects {
            if r.surf != Surf::Road {
                continue;
            }
            if !first {
                s.push(',');
            }
            first = false;
            s.push_str(&format!("[{},{},{},{}]", r.c.x, r.c.z, r.hu, r.hw));
        }
        s.push_str("],\"buildings\":[");
        s.push_str(
            &self
                .course
                .buildings
                .iter()
                .map(|(c, h, _, _)| format!("[{},{},{},{}]", c.x, c.z, h.x, h.z))
                .collect::<Vec<_>>()
                .join(","),
        );
        s.push_str(&format!(
            "]}},\"sizes\":{{\"globals\":{},\"slots\":{},\"inst\":{},\"hud\":{},\"vertex\":{}}}}}",
            GLOBALS_F32,
            CAM_SLOTS,
            INST_F32,
            HUD_F32,
            core::mem::size_of::<Vertex>()
        ));
        s
    }
}

/// Closest point on (or in) a box and whether the query point is inside. For inside
/// points the result is the nearest point on the boundary.
fn obb_closest(o: &Obb, p: V2) -> (V2, bool) {
    let d = p - o.c;
    let l = o.ax.left();
    let (u, w) = (d.dot(o.ax), d.dot(l));
    let inside = u.abs() <= o.hu && w.abs() <= o.hw;
    if inside {
        // Push out through the nearest face.
        let du = o.hu - u.abs();
        let dw = o.hw - w.abs();
        let (u2, w2) = if du < dw { (o.hu * u.signum(), w) } else { (u, o.hw * w.signum()) };
        (o.c + o.ax * u2 + l * w2, true)
    } else {
        (o.c + o.ax * clamp(u, -o.hu, o.hu) + l * clamp(w, -o.hw, o.hw), false)
    }
}

fn obb_dist(o: &Obb, p: V2) -> f32 {
    let (q, inside) = obb_closest(o, p);
    if inside {
        0.0
    } else {
        q.dist(p)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A player drives the first lesson through the input path (steering sign included),
    /// at a smooth frame rate and at the slow frames of a weak device.
    #[test]
    fn manual_first_lesson_passes() {
        for dt in [1.0f32 / 60.0, 0.1] {
            let mut g = Game::new();
            assert!(g.start_lesson(0, false));
            let run = |g: &mut Game, secs: f32| {
                let mut t = 0.0;
                while t < secs {
                    g.frame(dt, 1.7);
                    t += dt;
                }
            };
            run(&mut g, 1.0);
            g.command(cmd::BELT, 0);
            g.input.brake = 1.0;
            run(&mut g, 0.8);
            g.command(cmd::ENGINE, 0);
            run(&mut g, 0.6);
            g.command(cmd::GEAR, 3);
            run(&mut g, 0.6);
            g.command(cmd::PBRAKE, 0);
            run(&mut g, 0.6);
            g.command(cmd::SIGNAL, -1);
            run(&mut g, 0.6);
            assert_eq!(g.hud[hud::STEP], 6.0, "start-up steps (dt {dt})");
            g.input.brake = 0.0;
            // Route polyline as the minimap gets it.
            let pts: Vec<V2> = g.route.chunks(2).filter(|c| !c[0].is_nan()).map(|c| v2(c[0], c[1])).collect();
            let mut t = 0.0;
            while g.mode == MODE_LESSON && g.hud[hud::STEP] < 8.0 && t < 120.0 {
                let p = v2(g.hud[hud::X], g.hud[hud::Z]);
                let near = (0..pts.len()).min_by(|a, b| pts[*a].dist(p).partial_cmp(&pts[*b].dist(p)).unwrap()).unwrap();
                let mut k = near;
                while k + 1 < pts.len() && pts[k].dist(p) < 7.0 {
                    k += 1;
                }
                let d = pts[k] - p;
                let err = wrap_angle((-d.x).atan2(-d.z) - g.hud[hud::YAW]);
                // Host convention: positive steer is to the right, positive yaw error is to the left.
                g.input.steer = clamp(-err * 2.0, -1.0, 1.0);
                let stopping = g.hud[hud::STEP] == 7.0 && g.hud[hud::DIST] < 1.2;
                let target = if g.hud[hud::STEP] == 7.0 && g.hud[hud::DIST] < 10.0 { 5.0 } else { 11.0 };
                g.input.throttle = if !stopping && g.hud[hud::SPEED] < target { 0.6 } else { 0.0 };
                g.input.brake = if stopping { 1.0 } else { 0.0 };
                g.frame(dt, 1.7);
                t += dt;
            }
            assert_eq!(g.hud[hud::STEP], 8.0, "did not stop in the box (dt {dt}, t {t})");
            g.input = Input { brake: 1.0, ..Input::default() };
            g.command(cmd::GEAR, 0);
            run(&mut g, 0.6);
            g.command(cmd::PBRAKE, 0);
            run(&mut g, 0.6);
            g.command(cmd::ENGINE, 0);
            run(&mut g, 1.0);
            assert_eq!(g.mode, MODE_RESULT, "lesson did not finish (dt {dt}, step {})", g.hud[hud::STEP]);
            assert_eq!(g.hud[hud::PASSED], 1.0);
            assert_eq!(g.hud[hud::SCORE], 100.0, "penalties: {:?} (dt {dt})", g.log);
        }
    }

    #[test]
    fn frames_run_in_every_mode() {
        let mut g = Game::new();
        assert!(g.meta.starts_with('{') && g.meta.ends_with('}'));
        assert_eq!(g.mesh_table.len() / 4, 26);
        for _ in 0..30 {
            g.frame(1.0 / 60.0, 1.7);
        }
        // Demo lesson runs and finishes with a full score.
        for vi in [0usize, 3] {
            g.select_vehicle(vi);
            assert!(g.start_lesson(0, true));
            let mut t = 0.0;
            while g.mode == MODE_LESSON && t < 120.0 {
                g.frame(1.0 / 60.0, 1.7);
                t += 1.0 / 60.0;
            }
            assert_eq!(g.mode, MODE_RESULT, "lesson did not finish");
            assert_eq!(g.hud[hud::SCORE], 100.0);
            assert_eq!(g.hud[hud::PASSED], 1.0);
            assert!(g.globals.iter().all(|x| x.is_finite()));
            assert!(g.inst.iter().all(|x| x.is_finite()));
            g.to_menu();
        }
        // Free roam: get out, walk, get back in.
        g.start_free();
        for _ in 0..30 {
            g.frame(1.0 / 60.0, 1.7);
        }
        g.command(cmd::EXIT, 0);
        assert!(g.on_foot);
        g.input.walk_f = 1.0;
        for _ in 0..60 {
            g.frame(1.0 / 60.0, 1.7);
        }
        g.input.walk_f = -1.0;
        for _ in 0..90 {
            g.frame(1.0 / 60.0, 1.7);
        }
        assert!(g.inst.iter().all(|x| x.is_finite()));
        for cam in 0..3 {
            g.command(cmd::CAMERA, cam);
            g.frame(1.0 / 60.0, 1.7);
            assert!(g.globals.iter().all(|x| x.is_finite()));
        }
    }
}
