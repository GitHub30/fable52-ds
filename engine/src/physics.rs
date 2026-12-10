//! Rigid-body vehicle dynamics: ray-cast suspension, slip-limited tyres,
//! automatic transmission with creep, and collisions against course obstacles.

use crate::course::*;
use crate::math::*;
use crate::vehicle::*;

pub const G: f32 = 9.81;
pub const SUBSTEP: f32 = 1.0 / 240.0;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum Gear {
    P = 0,
    R = 1,
    N = 2,
    D = 3,
}

impl Gear {
    pub fn from_u8(v: u8) -> Gear {
        match v {
            1 => Gear::R,
            2 => Gear::N,
            3 => Gear::D,
            _ => Gear::P,
        }
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Controls {
    /// -1 (full right) .. +1 (full left).
    pub steer: f32,
    pub throttle: f32,
    pub brake: f32,
    pub gear: Gear,
    pub pbrake: bool,
}

impl Default for Controls {
    fn default() -> Self {
        Controls { steer: 0.0, throttle: 0.0, brake: 0.0, gear: Gear::P, pbrake: true }
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Wheel {
    /// Wheel centre at static ride height, relative to the centre of mass (body frame).
    pub attach: V3,
    pub axle: usize,
    /// +1 right, -1 left.
    pub side: f32,
    pub k: f32,
    pub c: f32,
    pub x0: f32,
    pub static_load: f32,
    /// Suspension displacement from the static position (+ = compressed).
    pub d: f32,
    pub d_prev: f32,
    pub steer: f32,
    pub spin: f32,
    pub omega: f32,
    pub load: f32,
    pub contact: bool,
    pub surf: Surf,
    /// 0..1 sliding intensity for audio and marks.
    pub slip: f32,
    pub locked: bool,
    // Per-step scratch.
    n: V3,
    r: V3,
    acc_long: f32,
    acc_lat: f32,
}

#[derive(Clone, Copy, Debug)]
pub struct HitEvent {
    pub kind: Obstacle,
    pub speed: f32,
}

/// What a vehicle shoved while it moved: a prop or another vehicle.
#[derive(Clone, Copy, Debug)]
pub enum Target {
    Prop(u16),
    Vehicle(u16),
}

/// Impulse on the obstacle, how far it was pushed out of the way, and the contact point.
#[derive(Clone, Copy, Debug)]
pub struct Push {
    pub target: Target,
    pub j: V2,
    pub shift: V2,
    pub at: V2,
}

#[derive(Clone)]
pub struct Vehicle {
    pub spec: usize,
    pub pos: V3,
    pub rot: Quat,
    pub vel: V3,
    pub ang: V3,
    pub mass: f32,
    pub inertia: V3,
    pub wheels: Vec<Wheel>,
    pub ctl: Controls,
    pub engine_on: bool,
    /// Current virtual steering angle (rad, + = left).
    pub steer_angle: f32,
    pub rpm: f32,
    /// Hybrid running on the electric motor only.
    pub ev_mode: bool,
    /// Signed forward speed (m/s).
    pub speed: f32,
    /// Longitudinal acceleration (m/s^2), smoothed.
    pub accel: f32,
    pub hits: Vec<HitEvent>,
    pub pushes: Vec<Push>,
    pub drive_out: f32,
    pub skid: f32,
    prev_speed: f32,
    shift_gear: u8,
}

/// A parked or moving vehicle's footprint for collisions.
pub fn footprint(spec: &Spec, pos: V3, rot: Quat) -> Obb {
    let f = rot.rot(v3(0.0, 0.0, -1.0)).xz().norm();
    let mid = (spec.front + spec.rear) * 0.5 - spec.com.z;
    let c = pos.xz() - f * mid;
    // Obb local +u = `ax`; use the vehicle's forward as u.
    Obb { c, ax: f, hu: spec.len * 0.5, hw: spec.half_width(), kind: Obstacle::Vehicle, inv_mass: 0.0, id: NO_ID }
}

impl Vehicle {
    /// Create a vehicle resting at a ground position with the given heading.
    pub fn new(spec_idx: usize, spec: &Spec, origin: V2, yaw: f32, course: &Course) -> Vehicle {
        let rot = Quat::from_yaw(yaw);
        let h = course.height(origin);
        let pos = origin.v3(h) + rot.rot(spec.com);
        let x0 = G / (TAU * spec.susp_freq).powi(2);
        // Static axle loads from the centre-of-mass position.
        let front_z = spec.axles[0].z;
        let rear_z = spec.rear_z;
        let share_front = (rear_z - spec.com.z) / (rear_z - front_z);
        let rear_axles = (spec.axles.len() - 1) as f32;
        let mut wheels = Vec::new();
        for (ai, a) in spec.axles.iter().enumerate() {
            let axle_load = spec.mass * G * if ai == 0 { share_front } else { (1.0 - share_front) / rear_axles };
            for side in [-1.0f32, 1.0] {
                let load = axle_load * 0.5;
                let k = load / x0;
                let c = 2.0 * spec.susp_damp * (k * load / G).sqrt();
                wheels.push(Wheel {
                    attach: v3(side * a.track * 0.5, spec.wheel_r - spec.com.y, a.z - spec.com.z),
                    axle: ai,
                    side,
                    k,
                    c,
                    x0,
                    static_load: load,
                    d: 0.0,
                    d_prev: 0.0,
                    steer: 0.0,
                    spin: 0.0,
                    omega: 0.0,
                    load,
                    contact: true,
                    surf: Surf::Road,
                    slip: 0.0,
                    locked: false,
                    n: V3::UP,
                    r: V3::ZERO,
                    acc_long: 0.0,
                    acc_lat: 0.0,
                });
            }
        }
        let (l, w, hh) = (spec.len, spec.width, spec.height * 0.7);
        let m = spec.mass;
        let inertia = v3(m / 12.0 * (hh * hh + l * l), m / 12.0 * (w * w + l * l), m / 12.0 * (w * w + hh * hh) * 1.6);
        Vehicle {
            spec: spec_idx,
            pos,
            rot,
            vel: V3::ZERO,
            ang: V3::ZERO,
            mass: m,
            inertia,
            wheels,
            ctl: Controls::default(),
            engine_on: false,
            steer_angle: 0.0,
            rpm: 0.0,
            ev_mode: false,
            speed: 0.0,
            accel: 0.0,
            hits: Vec::new(),
            pushes: Vec::new(),
            drive_out: 0.0,
            skid: 0.0,
            prev_speed: 0.0,
            shift_gear: 1,
        }
    }

    #[inline]
    pub fn forward(&self) -> V3 {
        self.rot.rot(v3(0.0, 0.0, -1.0))
    }
    #[inline]
    pub fn right(&self) -> V3 {
        self.rot.rot(v3(1.0, 0.0, 0.0))
    }
    #[inline]
    pub fn up(&self) -> V3 {
        self.rot.rot(V3::UP)
    }
    pub fn yaw(&self) -> f32 {
        self.rot.yaw()
    }
    /// World position of a point given in design coordinates.
    pub fn design_point(&self, spec: &Spec, p: V3) -> V3 {
        self.pos + self.rot.rot(p - spec.com)
    }
    /// Ground position of the design origin (middle of the wheelbase).
    pub fn origin(&self, spec: &Spec) -> V2 {
        self.design_point(spec, V3::ZERO).xz()
    }
    pub fn wheel_centre(&self, w: &Wheel) -> V3 {
        self.pos + self.rot.rot(w.attach + v3(0.0, w.d, 0.0))
    }

    fn inv_inertia(&self, v: V3) -> V3 {
        let l = self.rot.inv_rot(v);
        self.rot.rot(v3(l.x / self.inertia.x, l.y / self.inertia.y, l.z / self.inertia.z))
    }

    pub fn apply_impulse(&mut self, j: V3, r: V3) {
        self.vel += j * (1.0 / self.mass);
        let t = r.cross(j);
        self.ang += self.inv_inertia(t);
    }

    fn eff_mass(&self, r: V3, dir: V3) -> f32 {
        let rc = r.cross(dir);
        let k = 1.0 / self.mass + rc.dot(self.inv_inertia(rc));
        1.0 / k
    }

    /// Advance the simulation by `dt` seconds (sub-stepped internally).
    pub fn step(&mut self, spec: &Spec, course: &Course, extra: &[Obb], dt: f32) {
        let n = ((dt / SUBSTEP).ceil() as i32).clamp(1, 12);
        let h = dt / n as f32;
        for _ in 0..n {
            self.substep(spec, course, extra, h);
        }
        // Derived values for the HUD and audio.
        let a = (self.speed - self.prev_speed) / dt.max(1e-4);
        self.accel += (a - self.accel) * damp(8.0, dt);
        self.prev_speed = self.speed;
        self.update_engine(spec, dt);
    }

    fn drive_force(&self, spec: &Spec) -> f32 {
        if !self.engine_on {
            return 0.0;
        }
        let dir = match self.ctl.gear {
            Gear::D => 1.0,
            Gear::R => -1.0,
            _ => return 0.0,
        };
        let vf = self.speed * dir;
        let scale = if dir < 0.0 { 0.55 } else { 1.0 };
        let fmax = (spec.drive_force * scale).min(spec.power / vf.max(1.0));
        let th = clamp(self.ctl.throttle, 0.0, 1.0);
        // Reverse is limited to a walking-pace top speed.
        let limiter = if dir < 0.0 { clamp((7.0 - vf) / 2.0, 0.0, 1.0) } else { 1.0 };
        let mut f = th * fmax * limiter;
        // Torque-converter creep.
        let creep = spec.creep_force * clamp(1.0 - vf / spec.creep_speed, 0.0, 1.0);
        f += creep * (1.0 - th);
        // Engine braking / regeneration when coasting above creep speed.
        if th < 0.03 && vf > spec.creep_speed {
            f -= self.mass * 0.32 * clamp((vf - spec.creep_speed) / 1.5, 0.0, 1.0);
        }
        f * dir
    }

    fn substep(&mut self, spec: &Spec, course: &Course, extra: &[Obb], h: f32) {
        let up = self.up();
        let fwd = self.forward();

        // --- Steering (first-order lag towards the commanded angle).
        let target = clamp(self.ctl.steer, -1.0, 1.0) * spec.max_steer;
        self.steer_angle = approach(self.steer_angle, target, spec.max_steer * 5.0 * h);
        let tan_d = self.steer_angle.tan();
        for w in self.wheels.iter_mut() {
            let a = &spec.axles[w.axle];
            if a.steer && tan_d.abs() > 1e-5 {
                let turn_r = spec.wheelbase / tan_d;
                let lw = spec.rear_z - a.z;
                let x = w.attach.x;
                w.steer = (lw / (turn_r + x)).atan();
            } else {
                w.steer = 0.0;
            }
        }

        // --- External forces.
        let mut force = v3(0.0, -G * self.mass, 0.0);
        let mut torque = V3::ZERO;
        let sp = self.vel.len();
        force -= self.vel * (spec.drag * sp);

        // --- Suspension.
        let droop = 0.16;
        for i in 0..self.wheels.len() {
            let w = self.wheels[i];
            let a_world = self.pos + self.rot.rot(w.attach);
            let wf = self.rot.rot(Quat::from_yaw(w.steer).rot(v3(0.0, 0.0, -1.0)));
            let f2 = wf.xz().norm();
            let rad = spec.wheel_r;
            // Footprint-smoothed ground height (the tyre is a circle, not a point).
            let offs = [-0.8f32, -0.4, 0.0, 0.4, 0.8];
            let foot = |c: V2| -> (f32, f32, f32, Surf) {
                let mut best = f32::MIN;
                let mut lo = f32::MAX;
                let mut hi = f32::MIN;
                let mut surf = Surf::Road;
                for (k, o) in offs.iter().enumerate() {
                    let g = course.ground(c + f2 * (o * rad));
                    if k == 2 {
                        surf = g.surf;
                    }
                    lo = lo.min(g.h);
                    hi = hi.max(g.h);
                    let e = g.h + rad * ((1.0 - o * o).sqrt() - 1.0);
                    if e > best {
                        best = e;
                    }
                }
                (best, lo, hi, surf)
            };
            // The wheel centre moves along the body's up axis.
            let c2 = (a_world + up * w.d).xz();
            let (gh, lo, hi, surf) = foot(c2);
            let mut normal = V3::UP;
            if hi - lo > 1e-4 || gh.abs() > 1e-4 {
                let e = 0.12;
                let hx = foot(c2 + v2(e, 0.0)).0 - foot(c2 - v2(e, 0.0)).0;
                let hz = foot(c2 + v2(0.0, e)).0 - foot(c2 - v2(0.0, e)).0;
                let sx = clamp(hx / (2.0 * e), -0.6, 0.6);
                let sz = clamp(hz / (2.0 * e), -0.6, 0.6);
                normal = v3(-sx, 1.0, -sz).norm();
            }
            let uy = up.y.max(0.3);
            let mut d = (gh + rad - a_world.y) / uy;
            let wm = &mut self.wheels[i];
            wm.surf = surf;
            wm.acc_long = 0.0;
            wm.acc_lat = 0.0;
            if d < -droop {
                wm.d = -droop;
                wm.d_prev = -droop;
                wm.contact = false;
                wm.load = 0.0;
                wm.slip = 0.0;
                continue;
            }
            let mut fs = 0.0;
            if d > spec.susp_bump {
                fs += (d - spec.susp_bump) * wm.k * 7.0;
                d = spec.susp_bump + (d - spec.susp_bump) * 0.2;
            }
            let rate = clamp((d - wm.d_prev) / h, -2.5, 2.5);
            fs += wm.k * (wm.x0 + d) + wm.c * rate;
            fs = clamp(fs, 0.0, wm.static_load * 5.0);
            wm.d_prev = d;
            wm.d = d;
            wm.contact = true;
            wm.load = fs;
            wm.n = normal;
            let centre = a_world + up * d;
            let contact = centre - normal * rad;
            wm.r = contact - self.pos;
            let fv = normal * fs;
            force += fv;
            torque += wm.r.cross(fv);
        }

        // --- Integrate velocities.
        self.vel += force * (h / self.mass);
        let iw = v3(self.inertia.x, self.inertia.y, self.inertia.z);
        let wl = self.rot.inv_rot(self.ang);
        let gyro = self.rot.rot(wl.cross(wl.mul_comp(iw)));
        self.ang += self.inv_inertia(torque - gyro) * h;
        self.ang = self.ang * (1.0 - 0.05 * h);

        // --- Tyre forces as sequential impulses.
        let total_drive = self.drive_force(spec);
        self.drive_out = total_drive;
        let driven: f32 = self.wheels.iter().filter(|w| spec.axles[w.axle].drive && w.contact).count() as f32;
        let brake = clamp(self.ctl.brake, 0.0, 1.0);
        let large = spec.class == Class::Large;
        let c_stiff = if large { 8.0 } else { 14.0 };
        let roll_keep = if large { 0.3 } else { 0.55 };
        let mut skid: f32 = 0.0;
        let body_fwd = self.forward();
        for iter in 0..2 {
            for i in 0..self.wheels.len() {
                let w = self.wheels[i];
                if !w.contact || w.load <= 1.0 {
                    continue;
                }
                let a = &spec.axles[w.axle];
                let n = w.n;
                let wf = self.rot.rot(Quat::from_yaw(w.steer).rot(v3(0.0, 0.0, -1.0)));
                let fg = (wf - n * wf.dot(n)).norm();
                let sg = fg.cross(n);
                let mu = match w.surf {
                    Surf::Grass => 0.55,
                    Surf::Curb => 0.75,
                    _ => 0.95,
                };
                let limit = mu * w.load * h;
                // Lateral force acts part-way up towards the centre of mass to limit body roll.
                let lift = (-w.r.dot(up)) * (1.0 - roll_keep);
                // Tandem rear axles act as one axle at the centre of the group; otherwise
                // they would fight each other in every turn.
                let shift = if a.steer { V3::ZERO } else { body_fwd * (a.z - spec.rear_z) };
                let r_lat = w.r + shift + up * lift;
                let r_long = w.r + up * ((-w.r.dot(up)) * 0.25);
                let vc = self.vel + self.ang.cross(w.r);
                let v_long = vc.dot(fg);
                let v_lat = (self.vel + self.ang.cross(w.r + shift)).dot(sg);

                // Longitudinal: drive (once), then brake / rolling resistance as a clamped constraint.
                let mut d_long = 0.0;
                if iter == 0 && a.drive && driven > 0.0 {
                    d_long += total_drive / driven * h;
                }
                let mut cap = brake * spec.brake_force * a.brake * 0.5 + 0.013 * w.load;
                if a.pbrake && self.ctl.pbrake {
                    cap += self.mass * G * 0.22;
                }
                if a.drive && self.ctl.gear == Gear::P {
                    cap += self.mass * G * 0.6;
                }
                let m_long = self.eff_mass(r_long, fg);
                let v_after = v_long + d_long / m_long;
                let want = -v_after * m_long;
                // Share the stopping impulse so wheels do not fight each other.
                let jb = clamp(want, -cap * h, cap * h);
                d_long += jb;

                // Lateral: linear tyre up to the friction limit, never overshooting.
                let m_lat = self.eff_mass(r_lat, sg);
                let alpha = v_lat.abs().atan2(v_long.abs() + 0.6);
                let lin = c_stiff * w.load * alpha * h;
                let stop = v_lat.abs() * m_lat;
                let jl = -v_lat.signum() * stop.min(lin.max(stop * 0.25));

                // Friction circle on the accumulated impulse.
                let (ol, oa) = (w.acc_long, w.acc_lat);
                let (mut nl, mut na) = (ol + d_long, oa + jl);
                let mag = (nl * nl + na * na).sqrt();
                let mut sliding = 0.0;
                if mag > limit {
                    let k = limit / mag;
                    nl *= k;
                    na *= k;
                    sliding = clamp((mag - limit) / limit.max(1e-3), 0.0, 1.0);
                }
                let (jl_long, jl_lat) = (nl - ol, na - oa);
                self.apply_impulse(fg * jl_long, r_long);
                self.apply_impulse(sg * jl_lat, r_lat);
                let wm = &mut self.wheels[i];
                wm.acc_long = nl;
                wm.acc_lat = na;
                if iter == 1 {
                    wm.slip = sliding * clamp(vc.len() / 3.0, 0.0, 1.0);
                    wm.locked = brake > 0.9 && sliding > 0.2;
                    skid = skid.max(wm.slip);
                    let roll = if wm.locked { 0.0 } else { v_long / spec.wheel_r };
                    wm.omega = roll;
                    wm.spin = wrap_angle(wm.spin + roll * h);
                }
            }
        }
        self.skid = skid;

        // --- Integrate pose.
        self.pos += self.vel * h;
        self.rot = self.rot.integrate(self.ang, h);

        // --- Collisions with obstacles (2D footprint).
        self.collide(spec, course, extra);

        self.speed = self.vel.dot(fwd);
    }

    fn collide(&mut self, spec: &Spec, course: &Course, extra: &[Obb]) {
        let me = footprint(spec, self.pos, self.rot);
        let reach = (me.hu * me.hu + me.hw * me.hw).sqrt();
        let (u, wv) = (me.ax, me.ax.left());
        for c in &course.circles {
            let q = c.p - me.c;
            if q.x.abs() > reach + c.r || q.z.abs() > reach + c.r {
                continue;
            }
            let (lu, lw) = (q.dot(u), q.dot(wv));
            let (cu, cw) = (clamp(lu, -me.hu, me.hu), clamp(lw, -me.hw, me.hw));
            let (du, dw) = (lu - cu, lw - cw);
            let d2 = du * du + dw * dw;
            if d2 >= c.r * c.r {
                continue;
            }
            // Normal from the vehicle towards the obstacle.
            let (n, pen) = if d2 > 1e-8 {
                let d = d2.sqrt();
                ((u * du + wv * dw) * (1.0 / d), c.r - d)
            } else {
                // Centre inside the footprint: push out through the nearest face.
                let pu = me.hu - lu.abs();
                let pw = me.hw - lw.abs();
                if pu < pw {
                    (u * lu.signum(), pu + c.r)
                } else {
                    (wv * lw.signum(), pw + c.r)
                }
            };
            let contact = me.c + u * cu + wv * cw;
            self.resolve(n, pen, contact, c.kind, 0.0);
        }
        for (k, pr) in course.props.iter().enumerate() {
            let Some((pc, pr_r)) = pr.shape() else { continue };
            let q = pc - me.c;
            if q.x.abs() > reach + pr_r || q.z.abs() > reach + pr_r {
                continue;
            }
            let (lu, lw) = (q.dot(u), q.dot(wv));
            let (cu, cw) = (clamp(lu, -me.hu, me.hu), clamp(lw, -me.hw, me.hw));
            let (du, dw) = (lu - cu, lw - cw);
            let d2 = du * du + dw * dw;
            if d2 >= pr_r * pr_r {
                continue;
            }
            let (n, pen) = if d2 > 1e-8 {
                let d = d2.sqrt();
                ((u * du + wv * dw) * (1.0 / d), pr_r - d)
            } else {
                let pu = me.hu - lu.abs();
                let pw = me.hw - lw.abs();
                if pu < pw { (u * lu.signum(), pu + pr_r) } else { (wv * lw.signum(), pw + pr_r) }
            };
            let contact = me.c + u * cu + wv * cw;
            let (j, shift) = self.resolve(n, pen, contact, pr.kind, pr.inv_mass());
            if j != 0.0 || shift != 0.0 || pr.inv_mass() == 0.0 && pen > 0.0 {
                // Trees feel the blow even though they hold.
                let jj = if pr.inv_mass() == 0.0 { j.max(0.0) } else { j };
                self.pushes.push(Push { target: Target::Prop(k as u16), j: n * jj, shift: n * shift, at: contact });
            }
        }
        for o in course.obbs.iter().chain(extra.iter()) {
            let q = o.c - me.c;
            let reach_o = (o.hu * o.hu + o.hw * o.hw).sqrt();
            if q.len() > reach + reach_o {
                continue;
            }
            if let Some((n, pen, contact)) = sat(&me, o) {
                let (j, shift) = self.resolve(n, pen, contact, o.kind, o.inv_mass);
                if o.id != NO_ID && (j > 0.0 || shift > 0.0) {
                    self.pushes.push(Push { target: Target::Vehicle(o.id), j: n * j, shift: n * shift, at: contact });
                }
            }
        }
    }

    /// Push the vehicle out along -n and cancel the approach velocity. `inv_o` is the
    /// obstacle's inverse mass (0 when it does not move); it takes its share of both.
    /// Returns the impulse given to the obstacle along n and how far it was pushed.
    fn resolve(&mut self, n: V2, pen: f32, contact: V2, kind: Obstacle, inv_o: f32) -> (f32, f32) {
        let n3 = v3(n.x, 0.0, n.z);
        let share = inv_o / (inv_o + 1.0 / self.mass);
        self.pos -= n3 * (pen * (1.0 - share));
        let r = v3(contact.x - self.pos.x, 0.0, contact.z - self.pos.z);
        let vp = self.vel + self.ang.cross(r);
        let vn = vp.dot(n3);
        let mut jo = 0.0;
        if vn > 0.0 {
            let m = 1.0 / (1.0 / self.eff_mass(r, n3) + inv_o);
            let e = if inv_o > 0.0 { 0.1 } else { 0.15 };
            let j = (1.0 + e) * vn * m;
            self.apply_impulse(n3 * -j, r);
            jo = j;
            // Knocking over a cone is not a crash for the vehicle, but the lesson still sees it.
            if vn > 0.15 {
                self.hits.push(HitEvent { kind, speed: vn });
            }
        }
        (jo, pen * share)
    }

    fn update_engine(&mut self, spec: &Spec, dt: f32) {
        let v = self.speed.abs();
        let th = if matches!(self.ctl.gear, Gear::D | Gear::R) { self.ctl.throttle } else { self.ctl.throttle * 0.6 };
        let mut target = 0.0;
        if self.engine_on {
            let span = spec.max_rpm - spec.idle_rpm;
            if spec.electric {
                // The motor only turns with the wheels: nothing runs at rest.
                self.ev_mode = true;
                target = spec.max_rpm * clamp(v / 22.0, 0.0, 1.0);
            } else if spec.hybrid {
                let need = th > 0.3 || v > 9.0;
                self.ev_mode = !need;
                target = if need { spec.idle_rpm + span * clamp(0.15 + th * 0.75 + v / 60.0, 0.0, 1.0) } else { 0.0 };
            } else if spec.class == Class::Large {
                // Stepped gears: a rising saw-tooth.
                let tops = [3.2f32, 6.0, 9.5, 13.5, 18.5, 26.0];
                let mut g = 0usize;
                while g + 1 < tops.len() && v > tops[g] * (0.7 + 0.3 * th.max(0.2)) {
                    g += 1;
                }
                self.shift_gear = g as u8 + 1;
                let lo = if g == 0 { 0.0 } else { tops[g - 1] * 0.55 };
                let frac = clamp((v - lo) / (tops[g] - lo), 0.0, 1.0);
                target = spec.idle_rpm + span * clamp(frac * (0.55 + 0.45 * th) + th * 0.12, 0.0, 1.0);
            } else {
                // CVT-like.
                target = spec.idle_rpm + span * clamp(th * 0.72 + v / 45.0, 0.0, 1.0);
            }
            if !spec.hybrid && !spec.electric {
                target = target.max(spec.idle_rpm);
            }
        } else {
            self.ev_mode = false;
        }
        self.rpm += (target - self.rpm) * damp(if target > self.rpm { 5.0 } else { 3.0 }, dt);
    }

    /// Set the vehicle at rest at a pose (used for spawning and resets).
    pub fn place(&mut self, spec: &Spec, origin: V2, yaw: f32, course: &Course) {
        let fresh = Vehicle::new(self.spec, spec, origin, yaw, course);
        let ctl = self.ctl;
        let engine = self.engine_on;
        *self = fresh;
        self.ctl = ctl;
        self.engine_on = engine;
    }

    /// True when the vehicle has tipped over or fallen out of the world.
    pub fn is_upset(&self) -> bool {
        self.up().y < 0.35 || !self.pos.y.is_finite() || self.pos.y < -5.0 || self.pos.y > 30.0
    }
}

/// Separating-axis test between two oriented boxes. Returns the normal from `a`
/// towards `b`, penetration depth and an approximate contact point.
pub fn sat(a: &Obb, b: &Obb) -> Option<(V2, f32, V2)> {
    let axes = [a.ax, a.ax.left(), b.ax, b.ax.left()];
    let d = b.c - a.c;
    let mut best = f32::MAX;
    let mut best_n = v2(0.0, 0.0);
    for ax in axes {
        let ra = a.hu * a.ax.dot(ax).abs() + a.hw * a.ax.left().dot(ax).abs();
        let rb = b.hu * b.ax.dot(ax).abs() + b.hw * b.ax.left().dot(ax).abs();
        let dist = d.dot(ax);
        let pen = ra + rb - dist.abs();
        if pen <= 0.0 {
            return None;
        }
        if pen < best {
            best = pen;
            best_n = if dist >= 0.0 { ax } else { -ax };
        }
    }
    // Contact: average of corners of each box inside the other.
    let mut sum = v2(0.0, 0.0);
    let mut cnt = 0.0;
    for p in a.corners() {
        if b.contains(p) {
            sum = sum + p;
            cnt += 1.0;
        }
    }
    for p in b.corners() {
        if a.contains(p) {
            sum = sum + p;
            cnt += 1.0;
        }
    }
    let contact = if cnt > 0.0 {
        sum * (1.0 / cnt)
    } else {
        // Edge-edge overlap: use the support point of `a` along the normal.
        let mut bestp = a.c;
        let mut bd = f32::MIN;
        for p in a.corners() {
            let s = (p - a.c).dot(best_n);
            if s > bd {
                bd = s;
                bestp = p;
            }
        }
        bestp
    };
    Some((best_n, best, contact))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn setup(key: &str, origin: V2, yaw: f32) -> (Course, Vec<Spec>, Vehicle, usize) {
        let course = Course::build();
        let specs = specs();
        let idx = specs.iter().position(|s| s.key == key).unwrap();
        let v = Vehicle::new(idx, &specs[idx], origin, yaw, &course);
        (course, specs, v, idx)
    }

    fn run(v: &mut Vehicle, spec: &Spec, course: &Course, secs: f32) {
        let steps = (secs * 60.0) as usize;
        for _ in 0..steps {
            v.step(spec, course, &[], 1.0 / 60.0);
        }
    }

    #[test]
    fn rests_without_drifting() {
        for key in ["hybrid", "kei", "truck_m", "truck_l", "bus"] {
            let (course, specs, mut v, i) = setup(key, v2(30.0, LOOP_Z + 1.75), 90.0 * DEG);
            let p0 = v.pos;
            run(&mut v, &specs[i], &course, 3.0);
            assert!((v.pos - p0).len() < 0.02, "{key} drifted {:?}", v.pos - p0);
            assert!(v.vel.len() < 0.01, "{key} vel {:?}", v.vel);
            assert!(v.wheels.iter().all(|w| w.contact && w.d.abs() < 0.02), "{key} ride height");
        }
    }

    #[test]
    fn creeps_and_brakes() {
        let (course, specs, mut v, i) = setup("hybrid", v2(60.0, LOOP_Z + 1.75), 90.0 * DEG);
        v.engine_on = true;
        v.ctl.gear = Gear::D;
        v.ctl.pbrake = false;
        run(&mut v, &specs[i], &course, 8.0);
        let kmh = v.speed * 3.6;
        assert!(kmh > 4.5 && kmh < 9.0, "creep speed {kmh}");
        // Full throttle accelerates briskly.
        v.ctl.throttle = 1.0;
        run(&mut v, &specs[i], &course, 4.0);
        assert!(v.speed * 3.6 > 40.0, "accel {}", v.speed * 3.6);
        // Braking stops in a plausible distance and then holds.
        v.ctl.throttle = 0.0;
        v.ctl.brake = 1.0;
        let x0 = v.pos.x;
        let v0 = v.speed;
        run(&mut v, &specs[i], &course, 4.0);
        let dist = (v.pos.x - x0).abs();
        let ideal = v0 * v0 / (2.0 * 0.9 * G);
        assert!(v.speed.abs() < 0.01, "still moving {}", v.speed);
        assert!(dist > ideal * 0.8 && dist < ideal * 1.6, "brake dist {dist} ideal {ideal}");
        assert!(v.pos.z - (LOOP_Z + 1.75) < 0.3 && v.pos.z - (LOOP_Z + 1.75) > -0.3, "kept straight {}", v.pos.z);
    }

    #[test]
    fn turning_circle_matches_spec() {
        for key in ["hybrid", "truck_l"] {
            let (course, specs, mut v, i) = setup(key, v2(0.0, 73.0), 90.0 * DEG);
            let s = &specs[i];
            v.engine_on = true;
            v.ctl.gear = Gear::D;
            v.ctl.pbrake = false;
            v.ctl.steer = 1.0;
            // Creep in a circle on the apron and measure the radius of the path of the
            // rear-axle centre.
            run(&mut v, s, &course, 3.0);
            let mut pts = Vec::new();
            for _ in 0..600 {
                v.step(s, &course, &[], 1.0 / 60.0);
                pts.push(v.design_point(s, v3(0.0, 0.0, s.rear_z)).xz());
            }
            let n = pts.len() as f32;
            let c = pts.iter().fold(v2(0.0, 0.0), |a, p| a + *p) * (1.0 / n);
            // Use yaw rate and speed instead of the centroid (a partial arc biases it).
            let _ = c;
            let yaw_rate = v.ang.y;
            let r_rear = (v.speed / yaw_rate).abs();
            let expect = s.wheelbase / s.max_steer.tan();
            assert!((r_rear - expect).abs() / expect < 0.12, "{key}: radius {r_rear} vs {expect}");
        }
    }

    #[test]
    fn rolls_back_on_the_hill_in_neutral() {
        let (course, specs, mut v, i) = setup("hybrid", v2(R3_X + LANE_SUB, HILL_Z0 + 6.0), 180.0 * DEG);
        let s = &specs[i];
        v.ctl.gear = Gear::N;
        v.ctl.pbrake = false;
        let z0 = v.pos.z;
        run(&mut v, s, &course, 3.0);
        // Facing south (uphill), it should roll back north.
        assert!(v.pos.z < z0 - 0.5, "rolled {}", v.pos.z - z0);
        // The parking brake holds it.
        v.ctl.pbrake = true;
        run(&mut v, s, &course, 2.0);
        let z1 = v.pos.z;
        run(&mut v, s, &course, 2.0);
        assert!((v.pos.z - z1).abs() < 0.01, "pbrake slip {}", v.pos.z - z1);
    }

    #[test]
    fn stops_at_a_wall() {
        let (course, specs, mut v, i) = setup("hybrid", v2(0.0, 78.0), 180.0 * DEG);
        let s = &specs[i];
        v.engine_on = true;
        v.ctl.gear = Gear::D;
        v.ctl.pbrake = false;
        v.ctl.throttle = 0.5;
        run(&mut v, s, &course, 6.0);
        // The school building's north wall is at z = 87; the car must not pass through it.
        let nose = v.design_point(s, v3(0.0, 0.5, s.front)).z;
        assert!(nose < 87.3, "nose at {nose}");
        assert!(!v.hits.is_empty());
        assert!(!v.is_upset());
    }
}
