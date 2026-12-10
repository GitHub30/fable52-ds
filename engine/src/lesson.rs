//! Lessons: routes, steps, scoring monitors and the demonstration driver.

use crate::course::*;
use crate::math::*;
use crate::physics::{Gear, Vehicle};
use crate::vehicle::{Class, Spec};
use crate::peds::{Car, Peds};

pub const PASS_SCORE: i32 = 70;
/// Speed limit inside the school grounds (m/s) with the tolerance used for scoring.
pub const SPEED_LIMIT: f32 = 40.0 / 3.6;

/// Commands shared by the player input layer and the demonstration driver.
pub mod cmd {
    pub const ENGINE: u8 = 1;
    pub const GEAR: u8 = 2;
    pub const PBRAKE: u8 = 3;
    pub const SIGNAL: u8 = 4;
    pub const HAZARD: u8 = 5;
    pub const BELT: u8 = 6;
    pub const LIGHTS: u8 = 7;
    pub const HORN: u8 = 8;
    pub const CAMERA: u8 = 9;
    pub const EXIT: u8 = 10;
    pub const RESET: u8 = 11;
    pub const BEACON: u8 = 12;
}

/// Scoring events: (i18n key, points, fatal).
pub const EVENTS: [(&str, i32, bool); 17] = [
    ("", 0, false),
    ("kerb", -5, false),
    ("offroad", -20, false),
    ("offcourse", 0, true),
    ("pole", -20, false),
    ("crash", 0, true),
    ("nostop", -20, false),
    ("redlight", 0, true),
    ("speed", -10, false),
    ("nosignal", -5, false),
    ("belt", -10, false),
    ("rollback", -5, false),
    ("rollback2", -15, false),
    ("upset", 0, true),
    ("offroute", 0, false),
    ("pedestrian", 0, true),
    ("pedhit", 0, true),
];
pub const EV_KERB: u8 = 1;
pub const EV_OFFROAD: u8 = 2;
pub const EV_OFFCOURSE: u8 = 3;
pub const EV_POLE: u8 = 4;
pub const EV_CRASH: u8 = 5;
pub const EV_NOSTOP: u8 = 6;
pub const EV_REDLIGHT: u8 = 7;
pub const EV_SPEED: u8 = 8;
pub const EV_NOSIGNAL: u8 = 9;
pub const EV_BELT: u8 = 10;
pub const EV_ROLLBACK: u8 = 11;
pub const EV_ROLLBACK2: u8 = 12;
pub const EV_UPSET: u8 = 13;
pub const EV_OFFROUTE: u8 = 14;
pub const EV_PEDESTRIAN: u8 = 15;
pub const EV_PEDHIT: u8 = 16;

pub const LESSON_KEYS: [&str; 10] =
    ["engine", "loop", "scurve", "crank", "hill", "crossing", "signal", "turn", "parallel", "exam"];

pub fn available(id: usize, spec: &Spec) -> bool {
    if id >= LESSON_KEYS.len() {
        return false;
    }
    match spec.class {
        Class::Air => false,
        Class::Large => !matches!(id, 4 | 5 | 7 | 8),
        // The narrow courses are laid out for standard cars: a car with a long nose cannot
        // turn into them without leaving the road.
        Class::Car => !(spec.rear_z - spec.front > 3.9 && matches!(id, 2 | 3 | 9)),
    }
}

// ---------------------------------------------------------------------------------------
// Route geometry

#[derive(Clone)]
pub struct Leg {
    pub pts: Vec<V2>,
    pub cum: Vec<f32>,
    /// Signed curvature at each point (1/m, + = left).
    pub kappa: Vec<f32>,
    /// Demonstration speed at each point (m/s).
    pub vmax: Vec<f32>,
    pub reverse: bool,
}

impl Leg {
    pub fn new(raw: &[V2], reverse: bool) -> Leg {
        // Resample so that points are at most 0.75 m apart.
        let mut pts: Vec<V2> = Vec::new();
        for (i, &p) in raw.iter().enumerate() {
            if i == 0 {
                pts.push(p);
                continue;
            }
            let a = *pts.last().unwrap();
            let d = a.dist(p);
            if d < 0.02 {
                continue;
            }
            let n = (d / 0.75).ceil() as usize;
            for k in 1..=n {
                pts.push(a + (p - a) * (k as f32 / n as f32));
            }
        }
        let n = pts.len();
        let mut cum = vec![0.0; n];
        for i in 1..n {
            cum[i] = cum[i - 1] + pts[i].dist(pts[i - 1]);
        }
        let mut leg = Leg { pts, cum, kappa: vec![0.0; n], vmax: vec![0.0; n], reverse };
        leg.compute_curvature();
        leg
    }

    fn compute_curvature(&mut self) {
        let n = self.pts.len();
        let mut k = vec![0.0f32; n];
        for i in 1..n.saturating_sub(1) {
            let a = self.pts[i] - self.pts[i - 1];
            let b = self.pts[i + 1] - self.pts[i];
            let turn = wrap_angle(b.yaw() - a.yaw());
            k[i] = turn / ((a.len() + b.len()) * 0.5).max(1e-3);
        }
        // Light smoothing.
        let mut s = k.clone();
        for i in 1..n.saturating_sub(1) {
            s[i] = (k[i - 1] + 2.0 * k[i] + k[i + 1]) * 0.25;
        }
        self.kappa = s;
    }

    pub fn len(&self) -> f32 {
        *self.cum.last().unwrap_or(&0.0)
    }

    fn seg_at(&self, s: f32) -> usize {
        let n = self.pts.len();
        if n < 2 {
            return 0;
        }
        let (mut lo, mut hi) = (0usize, n - 2);
        while lo < hi {
            let mid = (lo + hi + 1) / 2;
            if self.cum[mid] <= s {
                lo = mid;
            } else {
                hi = mid - 1;
            }
        }
        lo
    }

    /// Position and direction at arc length `s` (extrapolated beyond both ends).
    pub fn at(&self, s: f32) -> (V2, V2) {
        let i = self.seg_at(s);
        let a = self.pts[i];
        let b = self.pts[i + 1];
        let d = (b - a).norm();
        (a + d * (s - self.cum[i]), d)
    }

    pub fn kappa_at(&self, s: f32) -> f32 {
        let i = self.seg_at(s.max(0.0).min(self.len()));
        let t = clamp((s - self.cum[i]) / (self.cum[i + 1] - self.cum[i]).max(1e-4), 0.0, 1.0);
        lerp(self.kappa[i], self.kappa[i + 1], t)
    }

    pub fn vmax_at(&self, s: f32) -> f32 {
        let i = self.seg_at(s.max(0.0).min(self.len()));
        let t = clamp((s - self.cum[i]) / (self.cum[i + 1] - self.cum[i]).max(1e-4), 0.0, 1.0);
        lerp(self.vmax[i], self.vmax[i + 1], t)
    }

    /// Closest point within an arc-length window. Returns (s, signed lateral offset, + = left).
    pub fn project(&self, p: V2, s_lo: f32, s_hi: f32) -> (f32, f32) {
        let n = self.pts.len();
        let i0 = self.seg_at(s_lo.max(0.0));
        let mut best = (0.0f32, 0.0f32, f32::MAX);
        let mut i = i0;
        while i + 1 < n && self.cum[i] <= s_hi {
            let a = self.pts[i];
            let b = self.pts[i + 1];
            let ab = b - a;
            let l2 = ab.dot(ab).max(1e-8);
            let t = clamp((p - a).dot(ab) / l2, 0.0, 1.0);
            let q = a + ab * t;
            let d = q.dist(p);
            if d < best.2 {
                let l = l2.sqrt();
                let lat = (p - a).dot((ab * (1.0 / l)).left());
                best = (self.cum[i] + l * t, lat, d);
            }
            i += 1;
        }
        (best.0, best.1)
    }

    /// Arc length of the point on the leg closest to `p` on the first pass that comes
    /// within a few metres of it at or after `from` (routes may visit a place twice).
    pub fn s_near(&self, p: V2, from: f32) -> f32 {
        let n = self.pts.len();
        let thresh = 4.5;
        let mut i = self.seg_at(from.max(0.0));
        let mut best: Option<(f32, f32)> = None;
        while i + 1 < n {
            let a = self.pts[i];
            let ab = self.pts[i + 1] - a;
            let l = ab.len().max(1e-4);
            let t = clamp((p - a).dot(ab) / (l * l), 0.0, 1.0);
            let d = (a + ab * t).dist(p);
            if d < thresh {
                if best.map_or(true, |b| d < b.1) {
                    best = Some((self.cum[i] + l * t, d));
                }
            } else if best.is_some() {
                break;
            }
            i += 1;
        }
        match best {
            Some(b) => b.0,
            None => self.project(p, from, f32::MAX).0,
        }
    }

    /// Fill the demonstration speed profile.
    fn plan_speed(&mut self, cruise: f32, a_lat: f32, slows: &[(f32, f32, f32)]) {
        let n = self.pts.len();
        for i in 0..n {
            let k = self.kappa[i].abs();
            let mut v = if k > 1e-4 { (a_lat / k).sqrt() } else { cruise };
            v = v.min(cruise);
            for &(s0, s1, vs) in slows {
                if self.cum[i] >= s0 && self.cum[i] <= s1 {
                    v = v.min(vs);
                }
            }
            self.vmax[i] = v.max(1.2);
        }
        // Brake early: limit by what can be reached with a gentle deceleration.
        for i in (0..n.saturating_sub(1)).rev() {
            let ds = self.cum[i + 1] - self.cum[i];
            let lim = (self.vmax[i + 1] * self.vmax[i + 1] + 2.0 * 0.9 * ds).sqrt();
            if self.vmax[i] > lim {
                self.vmax[i] = lim;
            }
        }
    }
}

fn rp(w: &[(f32, f32, f32)]) -> Vec<V2> {
    rounded_path(w, 0.4)
}

fn join(parts: &[Vec<V2>]) -> Vec<V2> {
    let mut out: Vec<V2> = Vec::new();
    for part in parts {
        for &p in part {
            if out.last().map_or(true, |l| l.dist(p) > 0.05) {
                out.push(p);
            }
        }
    }
    out
}

/// Shift a centre line towards the inside of its curves so that a vehicle whose rear
/// axle follows the result keeps similar clearance on both sides.
fn bias_inside(pts: &[V2], spec: &Spec, hw: f32) -> Vec<V2> {
    let leg = Leg::new(pts, false);
    let n = leg.pts.len();
    let f = spec.rear_z - spec.front;
    let w = spec.half_width();
    let max_shift = (hw - w - 0.3).max(0.0);
    // Smooth the curvature over a few metres so the offset fades in and out.
    let win = (f * 0.6).max(2.0);
    let mut out = Vec::with_capacity(n);
    for i in 0..n {
        let mut acc = 0.0;
        let mut wsum = 0.0;
        let mut j = i;
        while j > 0 && leg.cum[i] - leg.cum[j] < win {
            j -= 1;
        }
        while j < n && leg.cum[j] - leg.cum[i] < win {
            let wgt = 1.0 - ((leg.cum[j] - leg.cum[i]).abs() / win).min(1.0);
            acc += leg.kappa[j] * wgt;
            wsum += wgt;
            j += 1;
        }
        let k = if wsum > 0.0 { acc / wsum } else { 0.0 };
        let shift = clamp(f * f * 0.25 * k / (1.0 + w * k.abs()), -max_shift, max_shift);
        let d = if i + 1 < n { (leg.pts[i + 1] - leg.pts[i]).norm() } else { (leg.pts[i] - leg.pts[i - 1]).norm() };
        out.push(leg.pts[i] + d.left() * shift);
    }
    out
}

/// How far the outer front wheel swings outside the rear-axle path in a turn of radius `r`.
fn swing(spec: &Spec, r: f32) -> f32 {
    let wt = spec.axles[0].track * 0.5 + spec.wheel_w * 0.5;
    ((r + wt) * (r + wt) + spec.wheelbase * spec.wheelbase).sqrt() - r
}

/// Smallest comfortable rear-axle radius for demonstration turns.
fn rho(spec: &Spec) -> f32 {
    spec.wheelbase / spec.max_steer.tan() * 1.1
}

/// Way-points through a two-corner crank. `p` are the four centre-line points of the
/// crank road. Returns (lateral offset of the entry line along the first turn direction,
/// corner way-points with radius, lateral offset of the exit line along the middle leg).
fn crank_points(p: &[V2], hw: f32, spec: &Spec) -> (f32, [(f32, f32, f32); 2], f32) {
    let w = spec.half_width();
    let f = spec.rear_z - spec.front;
    let r = rho(spec);
    let rf = ((r + w) * (r + w) + f * f).sqrt();
    let m = clamp((hw - w) * 0.35, 0.3, 0.9);
    let a = -(hw - w - m);
    let cy = (hw - m) - rf;
    let b = (cy + r).min(0.0).max(a);
    let d0 = (p[1] - p[0]).norm();
    let d1 = (p[2] - p[1]).norm();
    let d2 = (p[3] - p[2]).norm();
    let w1 = p[1] + d1 * a + d0 * b;
    let w2 = p[2] + d2 * a + d1 * b;
    (a, [(w1.x, w1.z, r), (w2.x, w2.z, r)], b)
}

// ---------------------------------------------------------------------------------------
// Lesson definition

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Goal {
    Belt,
    BrakeHeld,
    EngineOn,
    EngineOff,
    GearD,
    GearR,
    GearP,
    PbrakeOff,
    PbrakeOn,
    SignalR,
    /// Route progress reaches this arc length.
    Reach(f32),
    /// Come to a halt with the front bumper (forward legs) or the rear axle (reverse
    /// legs) inside this arc-length window.
    StopZone(f32, f32),
    /// Stay stopped for this many seconds.
    Hold(f32),
    /// Selector in P with the parking brake applied.
    Park,
}

#[derive(Clone, Copy, Debug)]
pub struct Step {
    pub key: &'static str,
    pub leg: usize,
    pub goal: Goal,
}

#[derive(Clone, Copy, Debug)]
pub struct StopReq {
    pub leg: usize,
    pub s: f32,
    /// Same coding as `StopLine::kind`.
    pub kind: u8,
}

#[derive(Clone, Copy, Debug)]
pub struct SigReq {
    pub leg: usize,
    pub s: f32,
    /// +1 = left, -1 = right.
    pub dir: i8,
}

/// Where the route passes over a crosswalk.
#[derive(Clone, Copy, Debug)]
pub struct CwReq {
    pub leg: usize,
    /// Route position (front of the vehicle) where it reaches the crosswalk's near edge.
    pub s: f32,
    pub idx: usize,
    /// Position across the crosswalk where the route passes.
    pub o: f32,
}

#[derive(Clone)]
pub struct Lesson {
    pub id: usize,
    pub start: V2,
    pub start_yaw: f32,
    /// Start with the engine off and the seat belt unfastened.
    pub cold: bool,
    pub legs: Vec<Leg>,
    pub steps: Vec<Step>,
    pub stops: Vec<StopReq>,
    pub sigs: Vec<SigReq>,
    pub cws: Vec<CwReq>,
}

struct Builder<'a> {
    c: &'a Course,
    large: bool,
    legs: Vec<Leg>,
    raw: Vec<(Vec<V2>, bool)>,
    slows: Vec<Vec<(V2, V2, f32)>>,
    steps: Vec<Step>,
    sig_marks: Vec<(usize, V2, i8, f32)>,
}

impl<'a> Builder<'a> {
    fn new(c: &'a Course, spec: &'a Spec) -> Builder<'a> {
        Builder {
            c,
            large: spec.class == Class::Large,
            legs: Vec::new(),
            raw: Vec::new(),
            slows: Vec::new(),
            steps: Vec::new(),
            sig_marks: Vec::new(),
        }
    }
    fn leg(&mut self, pts: Vec<V2>, reverse: bool) -> usize {
        self.legs.push(Leg::new(&pts, reverse));
        self.raw.push((pts, reverse));
        self.slows.push(Vec::new());
        self.legs.len() - 1
    }
    fn s(&self, leg: usize, p: V2) -> f32 {
        self.legs[leg].s_near(p, 0.0)
    }
    fn s_from(&self, leg: usize, p: V2, from: f32) -> f32 {
        self.legs[leg].s_near(p, from)
    }
    fn step(&mut self, key: &'static str, leg: usize, goal: Goal) {
        self.steps.push(Step { key, leg, goal });
    }
    fn reach(&mut self, key: &'static str, leg: usize, p: V2) {
        let s = self.s(leg, p);
        self.step(key, leg, Goal::Reach(s));
    }
    /// Stop zone between two points on the leg (order along the leg).
    fn zone(&mut self, key: &'static str, leg: usize, a: V2, b: V2, from: f32) {
        let s0 = self.s_from(leg, a, from);
        let s1 = self.s_from(leg, b, from);
        self.step(key, leg, Goal::StopZone(s0.min(s1), s0.max(s1)));
    }
    fn sig(&mut self, leg: usize, p: V2, dir: i8, from: f32) {
        self.sig_marks.push((leg, p, dir, from));
    }
    fn slow(&mut self, leg: usize, a: V2, b: V2, v: f32) {
        self.slows[leg].push((a, b, v));
    }
    fn park(&mut self, leg: usize) {
        self.step("park", leg, Goal::Park);
    }

    fn finish(mut self, id: usize, start: V2, start_yaw: f32, cold: bool) -> Lesson {
        let cruise = if self.large { 30.0 / 3.6 } else { 35.0 / 3.6 };
        let a_lat = if self.large { 0.9 } else { 1.3 };
        for (i, leg) in self.legs.iter_mut().enumerate() {
            let slows: Vec<(f32, f32, f32)> = self.slows[i]
                .iter()
                .map(|&(a, b, v)| {
                    let s0 = leg.s_near(a, 0.0);
                    let s1 = leg.s_near(b, s0);
                    (s0, s1, v)
                })
                .collect();
            let c = if leg.reverse { 1.3 } else { cruise };
            leg.plan_speed(c, a_lat, &slows);
        }
        // Stop requirements from the stop lines the route crosses.
        let mut stops: Vec<StopReq> = Vec::new();
        for (li, leg) in self.legs.iter().enumerate() {
            if leg.reverse {
                continue;
            }
            for sl in &self.c.stop_lines {
                let f = V2::from_yaw(sl.yaw);
                let l = f.left();
                let half = sl.half + 0.5;
                for i in 0..leg.pts.len() - 1 {
                    let (p, q) = (leg.pts[i], leg.pts[i + 1]);
                    let (dp, dq) = ((p - sl.p).dot(f), (q - sl.p).dot(f));
                    if dp < 0.0 && dq >= 0.0 {
                        let t = dp / (dp - dq);
                        let x = p + (q - p) * t;
                        if (x - sl.p).dot(l).abs() <= half && (q - p).norm().dot(f) > 0.8 {
                            stops.push(StopReq { leg: li, s: leg.cum[i] + p.dist(x), kind: sl.kind });
                        }
                    }
                }
            }
        }
        stops.sort_by(|a, b| (a.leg, a.s).partial_cmp(&(b.leg, b.s)).unwrap());
        let mut sigs: Vec<SigReq> = self
            .sig_marks
            .iter()
            .map(|&(leg, p, dir, from)| SigReq { leg, s: self.legs[leg].s_near(p, from), dir })
            .collect();
        sigs.sort_by(|a, b| (a.leg, a.s).partial_cmp(&(b.leg, b.s)).unwrap());
        // Crosswalks the route passes over.
        let mut cws: Vec<CwReq> = Vec::new();
        for (li, leg) in self.legs.iter().enumerate() {
            if leg.reverse {
                continue;
            }
            for (ci, cw) in self.c.crosswalks.iter().enumerate() {
                for i in 0..leg.pts.len() - 1 {
                    let (p, q) = (leg.pts[i], leg.pts[i + 1]);
                    let ((op, ap), (_, aq)) = (cw.local(p), cw.local(q));
                    if (ap < 0.0) != (aq < 0.0) {
                        let t = ap / (ap - aq);
                        let x = p + (q - p) * t;
                        let o = cw.local(x).0;
                        if o.abs() <= cw.half + 0.5 && op.is_finite() {
                            let s = leg.cum[i] + p.dist(x) - CROSSWALK_HD;
                            cws.push(CwReq { leg: li, s, idx: ci, o });
                        }
                    }
                }
            }
        }
        cws.sort_by(|a, b| (a.leg, a.s).partial_cmp(&(b.leg, b.s)).unwrap());
        Lesson { id, start, start_yaw, cold, legs: self.legs, steps: self.steps, stops, sigs, cws }
    }
}

const WEST: f32 = 90.0 * DEG;
const EAST: f32 = -90.0 * DEG;
const NORTH: f32 = 0.0;
/// Start / goal lane on the school apron.
pub const APRON_Z: f32 = 66.5;
pub const START: V2 = V2 { x: 20.0, z: APRON_Z };
const OUT: f32 = LOOP_Z + LANE_MAIN;
const INN: f32 = LOOP_Z - LANE_MAIN;

/// Build a lesson for a vehicle. Returns None when the lesson is not offered for its class.
pub fn build_lesson(id: usize, spec: &Spec, c: &Course) -> Option<Lesson> {
    if !available(id, spec) {
        return None;
    }
    let large = spec.class == Class::Large;
    let mut b = Builder::new(c, spec);
    // Junction radii by class.
    let rl = if large { 8.0 } else { 5.5 };
    let rr = if large { 9.0 } else { 7.0 };
    // Lane offset used before left turns (large vehicles start nearer the centre line).
    let lo = if large { 1.0 } else { LANE_MAIN };
    // Line on the outer lane of the loop: long vehicles keep nearer the centre line so the
    // front wheels have room to swing in the corners.
    let ol = if large { 1.1 } else { LANE_MAIN };
    let outz = LOOP_Z + ol;
    let depart = [(START.x + 14.0, APRON_Z, 0.0), (8.0, APRON_Z, 20.0), (-12.0, outz, 20.0)];
    let r_loop = LOOP_R + ol;
    // Line a large vehicle's rear axle takes out of a right turn into a main road.
    let xr = if large { (HW_MAIN - 0.35 - swing(spec, rr)).min(LANE_MAIN) } else { LANE_MAIN };
    let merge_pt = v2(-2.0, 64.0);
    match id {
        // ---- Engine start, moving off and stopping.
        0 => {
            let mut w = depart.to_vec();
            w.push((-78.0, outz, 0.0));
            let l = b.leg(rp(&w), false);
            b.step("belt", l, Goal::Belt);
            b.step("brake", l, Goal::BrakeHeld);
            b.step("engine", l, Goal::EngineOn);
            b.step("gear_d", l, Goal::GearD);
            b.step("pbrake_off", l, Goal::PbrakeOff);
            b.step("signal_r", l, Goal::SignalR);
            b.reach("go", l, v2(-22.0, OUT));
            b.zone("stop_here", l, v2(-56.0, OUT), v2(-64.0, OUT), 0.0);
            b.step("gear_p", l, Goal::GearP);
            b.step("pbrake_on", l, Goal::PbrakeOn);
            b.step("engine_off", l, Goal::EngineOff);
            b.sig(l, merge_pt, -1, 0.0);
            Some(b.finish(id, START, WEST, true))
        }
        // ---- One lap of the outer loop.
        1 => {
            let o = LOOP_X + ol;
            let r = r_loop;
            let mut w = depart.to_vec();
            w.extend_from_slice(&[
                (-o, outz, r),
                (-o, -outz, r),
                (o, -outz, r),
                (o, outz, r),
                (41.0, outz, 20.0),
                (25.0, APRON_Z, 20.0),
                (-12.0, APRON_Z, 0.0),
            ]);
            let l = b.leg(rp(&w), false);
            let half = b.legs[l].len() * 0.5;
            b.reach("depart", l, v2(-22.0, OUT));
            b.reach("loop_corner", l, v2(-o, 30.0));
            b.reach("loop_straight", l, v2(80.0, -OUT));
            let s = b.s_from(l, v2(80.0, OUT), half);
            b.step("loop_return", l, Goal::Reach(s));
            b.zone("stop_goal", l, v2(12.0, APRON_Z), v2(2.0, APRON_Z), half);
            b.park(l);
            b.sig(l, merge_pt, -1, 0.0);
            b.sig(l, v2(33.0, 64.0), 1, half);
            Some(b.finish(id, START, WEST, false))
        }
        // ---- S-curve.
        2 if !large => {
            let sx = c.s_exit.x;
            let road = &c.roads[c.idx_s];
            let mid: Vec<V2> =
                road.pts.iter().copied().filter(|p| p.z < R2_Z - 4.6 && p.z > -LOOP_Z + 9.0).collect();
            let mid = bias_inside(&mid, spec, HW_S);
            let zin = R2_Z - 1.0;
            let a = rp(&[(S_X - 34.0, R2_Z - LANE_SUB, 0.0), (S_X - 18.0, R2_Z - LANE_SUB, 10.0), (S_X - 11.0, zin, 10.0), (S_X, zin, 5.0), (S_X, R2_Z - 4.6, 0.0)]);
            // Leave from where the biased line ends: a step back to the centre line here
            // would swing a long nose across the outer edge.
            let end = *mid.last().unwrap();
            let e = rp(&[(end.x, end.z, 0.0), (sx, -INN, 5.2), (sx - 46.0, -INN, 0.0)]);
            let l = b.leg(join(&[a, mid, e]), false);
            b.reach("s_enter", l, v2(S_X, R2_Z - 6.0));
            let (p_mid, _) = road.at(road.length() * 0.5);
            b.reach("s_first", l, p_mid);
            b.reach("s_second", l, v2(sx, -LOOP_Z + 10.0));
            b.reach("exit_stop_left", l, v2(sx - 12.0, -INN));
            b.zone("pull_over", l, v2(sx - 22.0, -INN), v2(sx - 31.0, -INN), 0.0);
            b.park(l);
            b.sig(l, v2(S_X, zin), 1, 0.0);
            b.sig(l, v2(sx, -INN), 1, 0.0);
            b.slow(l, v2(S_X, R2_Z - 5.0), v2(sx, -LOOP_Z + 6.0), 2.1);
            Some(b.finish(id, v2(S_X - 26.0, R2_Z - LANE_SUB), EAST, false))
        }
        2 => {
            let sx = c.ls_exit.x;
            let road = &c.roads[c.idx_ls];
            let mid: Vec<V2> = road.pts.iter().copied().filter(|p| p.z < -9.5 && p.z > -LOOP_Z + 12.0).collect();
            let mid = bias_inside(&mid, spec, HW_LS);
            let xin = LS_X + 0.7;
            let a = rp(&[(LS_X + 52.0, LANE_MAIN, 0.0), (xin, LANE_MAIN, 8.5), (xin, -9.5, 0.0)]);
            let e = rp(&[(sx, -LOOP_Z + 12.0, 0.0), (sx + 0.6, -LOOP_Z + 1.2, rl), (sx - 60.0, -INN, 0.0)]);
            let l = b.leg(join(&[a, mid, e]), false);
            b.reach("s_enter_r", l, v2(xin, -8.0));
            let (p_mid, _) = road.at(road.length() * 0.5);
            b.reach("s_first", l, p_mid);
            b.reach("s_second", l, v2(sx, -LOOP_Z + 13.0));
            b.reach("exit_stop_left", l, v2(sx - 22.0, -INN));
            b.zone("pull_over", l, v2(sx - 34.0, -INN), v2(sx - 44.0, -INN), 0.0);
            b.park(l);
            b.sig(l, v2(xin, LANE_MAIN), -1, 0.0);
            b.sig(l, v2(sx, -INN), 1, 0.0);
            b.slow(l, v2(xin, 0.0), v2(sx, -LOOP_Z + 6.0), 2.3);
            Some(b.finish(id, v2(LS_X + 40.0, LANE_MAIN), WEST, false))
        }
        // ---- Crank.
        3 if !large => {
            let road = &c.roads[c.idx_crank];
            let (a_off, w, b_off) = crank_points(&road.pts, HW_CRANK, spec);
            let cx = c.crank_exit.x;
            let xin = CRANK_X + a_off;
            let xout = cx + b_off;
            let zin = R2_Z - 1.0;
            let pts = rp(&[
                (CRANK_X - 34.0, R2_Z - LANE_SUB, 0.0),
                (CRANK_X - 18.0, R2_Z - LANE_SUB, 10.0),
                (CRANK_X - 11.0, zin, 10.0),
                (xin, zin, 5.0),
                w[0],
                w[1],
                (xout, -LOOP_Z + 12.0, 8.0),
                (cx, -LOOP_Z + 7.0, 8.0),
                (cx, -INN, 5.2),
                (cx - 40.0, -INN, 0.0),
            ]);
            let l = b.leg(pts, false);
            b.reach("crank_enter", l, v2(xin, R2_Z - 7.0));
            b.reach("crank_first", l, (road.pts[1] + road.pts[2]) * 0.5);
            b.reach("crank_second", l, v2(xout, -LOOP_Z + 10.0));
            b.reach("exit_stop_left", l, v2(cx - 12.0, -INN));
            b.zone("pull_over", l, v2(cx - 21.0, -INN), v2(cx - 30.0, -INN), 0.0);
            b.park(l);
            b.sig(l, v2(xin, zin), 1, 0.0);
            b.sig(l, v2(cx, -INN), 1, 0.0);
            b.slow(l, v2(xin, R2_Z - 4.0), v2(cx, -LOOP_Z + 6.0), 1.9);
            Some(b.finish(id, v2(CRANK_X - 26.0, R2_Z - LANE_SUB), EAST, false))
        }
        3 => {
            let road = &c.roads[c.idx_lcrank];
            let (a_off, w, b_off) = crank_points(&road.pts, HW_LCRANK, spec);
            let cx = c.lcrank_exit.x;
            let xin = LCRANK_X + a_off;
            let xout = cx + b_off;
            // Enter far enough from the left kerb for the front wheels to swing.
            let xe = xin.max(LCRANK_X - HW_LCRANK + 0.5 + swing(spec, 8.5));
            let pts = rp(&[
                (LCRANK_X + 54.0, LANE_MAIN, 0.0),
                (xe, LANE_MAIN, 8.5),
                (xe, -9.0, 30.0),
                (xin, -16.0, 30.0),
                w[0],
                w[1],
                (xout, -LOOP_Z + 16.0, 12.0),
                (cx + 0.6, -LOOP_Z + 9.0, 12.0),
                (cx + 0.6, -LOOP_Z + 1.2, rl),
                (cx - 70.0, -INN, 0.0),
            ]);
            let l = b.leg(pts, false);
            b.reach("crank_enter_r", l, v2(xin, -10.0));
            b.reach("crank_first", l, (road.pts[1] + road.pts[2]) * 0.5);
            b.reach("crank_second", l, v2(xout, -LOOP_Z + 14.0));
            b.reach("exit_stop_left", l, v2(cx - 24.0, -INN));
            b.zone("pull_over", l, v2(cx - 36.0, -INN), v2(cx - 46.0, -INN), 0.0);
            b.park(l);
            b.sig(l, v2(xe, LANE_MAIN), -1, 0.0);
            b.sig(l, v2(cx, -INN), 1, 0.0);
            b.slow(l, v2(xe, 0.0), v2(cx, -LOOP_Z + 6.0), 2.0);
            Some(b.finish(id, v2(LCRANK_X + 40.0, LANE_MAIN), WEST, false))
        }
        // ---- Hill start.
        4 => {
            let x = R3_X + LANE_SUB;
            let pts = rp(&[(R3_X - 38.0, -LANE_MAIN, 0.0), (x, -LANE_MAIN, rr), (x, INN, rl), (-24.0, INN, 0.0)]);
            let l = b.leg(pts, false);
            b.reach("hill_enter", l, v2(x, 8.0));
            b.zone("hill_stop", l, v2(x, HILL_STOP.0), v2(x, HILL_STOP.1), 0.0);
            b.step("hill_pbrake", l, Goal::PbrakeOn);
            b.reach("hill_start", l, v2(x, HILL_Z0 + HILL_RAMP + 5.0));
            b.reach("hill_down", l, v2(x + 10.0, INN));
            b.zone("pull_over", l, v2(x + 18.0, INN), v2(x + 27.0, INN), 0.0);
            b.park(l);
            b.sig(l, v2(x, -LANE_MAIN), -1, 0.0);
            b.sig(l, v2(x, INN), 1, 0.0);
            b.slow(l, v2(x, HILL_Z0 + HILL_RAMP + HILL_TOP - 2.0), v2(x, LOOP_Z - 6.0), 3.4);
            Some(b.finish(id, v2(R3_X - 30.0, -LANE_MAIN), EAST, false))
        }
        // ---- Level crossing.
        5 => {
            let x = R4_X + LANE_SUB;
            let pts = rp(&[(R4_X - 38.0, -LANE_MAIN, 0.0), (x, -LANE_MAIN, rr), (x, INN, rl), (-4.0, INN, 0.0)]);
            let l = b.leg(pts, false);
            b.reach("xing_enter", l, v2(x, 8.0));
            b.zone("xing_stop", l, v2(x, XING_Z - 5.6), v2(x, XING_Z - 3.3), 0.0);
            b.step("xing_check", l, Goal::Hold(1.5));
            b.reach("xing_cross", l, v2(x, XING_Z + 7.0));
            b.reach("stop_left", l, v2(x + 7.0, INN));
            b.zone("pull_over", l, v2(x + 11.0, INN), v2(x + 19.0, INN), 0.0);
            b.park(l);
            b.sig(l, v2(x, -LANE_MAIN), -1, 0.0);
            b.sig(l, v2(x, INN), 1, 0.0);
            b.slow(l, v2(x, XING_Z - 4.0), v2(x, XING_Z + 5.0), 2.6);
            Some(b.finish(id, v2(R4_X - 30.0, -LANE_MAIN), EAST, false))
        }
        // ---- Signalised crossroads: cars turn right, large vehicles turn left.
        6 if !large => {
            let pts = rp(&[(-LANE_MAIN, 58.0, 0.0), (-LANE_MAIN, -LANE_MAIN, 6.0), (26.0, -LANE_MAIN, 0.0)]);
            let l = b.leg(pts, false);
            b.reach("signal_approach", l, v2(-LANE_MAIN, 4.0));
            b.reach("signal_right", l, v2(7.0, -LANE_MAIN));
            b.zone("pull_over", l, v2(11.0, -LANE_MAIN), v2(20.0, -LANE_MAIN), 0.0);
            b.park(l);
            b.sig(l, v2(-LANE_MAIN, -LANE_MAIN), -1, 0.0);
            Some(b.finish(id, v2(-LANE_MAIN, 46.0), NORTH, false))
        }
        6 => {
            let pts = rp(&[
                (-LANE_MAIN, 58.0, 0.0),
                (-LANE_MAIN, 30.0, 40.0),
                (-lo, lo, rl),
                (-26.0, lo, 40.0),
                (-40.0, LANE_MAIN, 40.0),
                (-62.0, LANE_MAIN, 0.0),
            ]);
            let l = b.leg(pts, false);
            b.reach("signal_approach", l, v2(-lo, 4.5));
            b.reach("signal_left", l, v2(-12.0, lo));
            b.zone("pull_over", l, v2(-44.0, LANE_MAIN), v2(-54.0, LANE_MAIN), 0.0);
            b.park(l);
            b.sig(l, v2(-lo, lo), 1, 0.0);
            Some(b.finish(id, v2(-LANE_MAIN, 49.0), NORTH, false))
        }
        // ---- Turning round in a side bay (reverse in, drive out the other way).
        7 => {
            let (bx, bz, _, hz) = BAY_TURN;
            let r = rho(spec).max(4.2);
            let zl = R5_Z - LANE_SUB;
            let zo = R5_Z - 0.35;
            let f = spec.rear_z - spec.front;
            let xa = bx + r;
            let l0 = b.leg(rp(&[(6.0, zl, 0.0), (bx - 12.0, zl, 12.0), (bx - 3.0, zo, 12.0), (xa + f + 5.0, zo, 0.0)]), false);
            let l1 = b.leg(rp(&[(xa + 2.5, zo, 0.0), (bx, zo, r), (bx, bz - hz + 1.6, 0.0)]), true);
            let zw = R5_Z + LANE_SUB - 0.3;
            let l2 = b.leg(rp(&[(bx, bz - hz + 1.2, 0.0), (bx, zw, r + 0.2), (bx - 26.0, R5_Z + LANE_SUB, 0.0)]), false);
            b.zone("turn_forward", l0, v2(xa + f - 0.5, zo), v2(xa + f + 0.7, zo), 0.0);
            b.step("gear_r", l0, Goal::GearR);
            b.zone("turn_back", l1, v2(bx, bz - hz + 3.4), v2(bx, bz - hz + 2.0), 0.0);
            b.step("gear_d", l1, Goal::GearD);
            b.reach("turn_out", l2, v2(bx - 9.0, R5_Z + LANE_SUB));
            b.zone("pull_over", l2, v2(bx - 12.0, R5_Z + LANE_SUB), v2(bx - 21.0, R5_Z + LANE_SUB), 0.0);
            b.park(l2);
            b.sig(l2, v2(bx, zw), -1, 0.0);
            b.slow(l0, v2(bx - 6.0, zo), v2(xa + f + 5.0, zo), 2.2);
            b.slow(l2, v2(bx, bz), v2(bx - 5.0, zw), 2.0);
            Some(b.finish(id, v2(13.0, zl), EAST, false))
        }
        // ---- Parallel parking.
        8 => {
            let (bx, bz, hx, _) = BAY_PARALLEL;
            let r = rho(spec).max(4.4);
            let zl = R5_Z - LANE_SUB;
            let f = spec.rear_z - spec.front;
            let rear = spec.rear - spec.rear_z;
            // Final rear-axle position: vehicle centred in the bay.
            let x_end = bx - (f - rear) * 0.5;
            let d = zl - bz;
            let th = (1.0 - d / (2.0 * r)).acos();
            let t = r * (th * 0.5).tan();
            let x_start = x_end + 2.0 * r * th.sin();
            let w1 = (x_start - t, zl, r);
            let w2 = (x_end + t, bz, r);
            let l0 = b.leg(rp(&[(bx - hx - 24.0, zl, 0.0), (x_start + f + 5.0, zl, 0.0)]), false);
            let l1 = b.leg(rp(&[(x_start + 2.5, zl, 0.0), w1, w2, (x_end - 0.9, bz, 0.0)]), true);
            let l2 = b.leg(rp(&[(x_end - 0.6, bz, 0.0), w2, w1, (x_start + 26.0, zl, 0.0)]), false);
            b.zone("para_forward", l0, v2(x_start + f - 0.5, zl), v2(x_start + f + 0.6, zl), 0.0);
            b.step("gear_r", l0, Goal::GearR);
            b.zone("para_back", l1, v2(x_end + 0.45, bz), v2(x_end - 0.45, bz), 0.0);
            b.step("gear_d", l1, Goal::GearD);
            b.reach("para_out", l2, v2(x_start + 4.0, zl));
            b.zone("pull_over", l2, v2(x_start + 12.0, zl), v2(x_start + 21.0, zl), 0.0);
            b.park(l2);
            b.sig(l2, v2(x_end + t, bz), -1, 0.0);
            b.slow(l2, v2(x_end, bz), v2(x_start, zl), 1.8);
            Some(b.finish(id, v2(bx - hx - 15.0, zl), EAST, false))
        }
        // ---- Final check: a combined route.
        9 if !large => {
            let o = LOOP_X + LANE_MAIN;
            let i = LOOP_X - LANE_MAIN;
            let sx = c.s_exit.x;
            let s_road = &c.roads[c.idx_s];
            let s_mid: Vec<V2> =
                s_road.pts.iter().copied().filter(|p| p.z < R2_Z - 4.6 && p.z > -LOOP_Z + 9.0).collect();
            let s_mid = bias_inside(&s_mid, spec, HW_S);
            let zin = R2_Z - 1.0;
            let mut w = depart.to_vec();
            w.extend_from_slice(&[
                (-o, OUT, r_loop),
                (-o, zin, rr),
                (S_X, zin, 5.0),
                (S_X, R2_Z - 4.6, 0.0),
            ]);
            let p1 = rp(&w);
            let c_road = &c.roads[c.idx_crank];
            let (a_off, cw, b_off) = crank_points(&c_road.pts, HW_CRANK, spec);
            let cx = c.crank_exit.x;
            let xin = CRANK_X + a_off;
            let xout = cx + b_off;
            let hx = R3_X + LANE_SUB;
            let xx = R4_X - LANE_SUB;
            let p2 = rp(&[
                (s_mid[s_mid.len() - 1].x, s_mid[s_mid.len() - 1].z, 0.0),
                (sx, -INN, 5.2),
                (-i, -INN, LOOP_R - LANE_MAIN),
                (-i, zin, rl),
                (xin, zin, 5.0),
                cw[0],
                cw[1],
                (xout, -LOOP_Z + 12.0, 8.0),
                (cx, -LOOP_Z + 7.0, 8.0),
                (cx, -OUT, 6.5),
                (LANE_MAIN, -OUT, rr),
                (LANE_MAIN, LANE_MAIN, 6.0),
                (hx, LANE_MAIN, rl),
                (hx, INN, rl),
                (xx, INN, rl),
                (xx, -LANE_MAIN, rr),
                (LANE_MAIN, -LANE_MAIN, 6.0),
                (LANE_MAIN, OUT, rr),
                (-15.0, OUT, 12.0),
                (-27.0, APRON_Z, 12.0),
                (-43.0, APRON_Z, 0.0),
            ]);
            let l = b.leg(join(&[p1, s_mid, p2]), false);
            let s_in = b.s(l, v2(S_X, R2_Z - 6.0));
            b.reach("depart", l, v2(-22.0, OUT));
            b.step("exam_to_s", l, Goal::Reach(s_in));
            let s_out = b.s_from(l, v2(sx, -LOOP_Z + 10.0), s_in);
            b.step("exam_s", l, Goal::Reach(s_out));
            let s_cin = b.s_from(l, v2(xin, R2_Z - 7.0), s_out);
            b.step("exam_to_crank", l, Goal::Reach(s_cin));
            let s_cout = b.s_from(l, v2(xout, -LOOP_Z + 10.0), s_cin);
            b.step("exam_crank", l, Goal::Reach(s_cout));
            let s_sig = b.s_from(l, v2(-8.0, LANE_MAIN), s_cout);
            b.step("exam_signal", l, Goal::Reach(s_sig));
            let s_h0 = b.s_from(l, v2(hx, HILL_STOP.0), s_sig);
            let s_h1 = b.s_from(l, v2(hx, HILL_STOP.1), s_sig);
            b.step("hill_stop", l, Goal::StopZone(s_h0, s_h1));
            b.step("hill_pbrake", l, Goal::PbrakeOn);
            let s_h2 = b.s_from(l, v2(hx, HILL_Z0 + HILL_RAMP + 5.0), s_h1);
            b.step("hill_start", l, Goal::Reach(s_h2));
            let s_x0 = b.s_from(l, v2(xx, XING_Z + 12.0), s_h2);
            b.step("exam_to_xing", l, Goal::Reach(s_x0));
            let s_x1 = b.s_from(l, v2(xx, XING_Z - 7.0), s_x0);
            b.step("exam_xing", l, Goal::Reach(s_x1));
            let s_r = b.s_from(l, v2(LANE_MAIN, 14.0), s_x1);
            b.step("exam_signal2", l, Goal::Reach(s_r));
            let s_a = b.s_from(l, v2(-12.0, OUT), s_r);
            b.step("exam_return", l, Goal::Reach(s_a));
            let z0 = b.s_from(l, v2(-31.0, APRON_Z), s_a);
            let z1 = b.s_from(l, v2(-40.0, APRON_Z), s_a);
            b.step("stop_goal", l, Goal::StopZone(z0, z1));
            b.park(l);
            b.sig(l, merge_pt, -1, 0.0);
            b.sig(l, v2(-o, zin), -1, 0.0);
            b.sig(l, v2(S_X, zin), 1, 0.0);
            b.sig(l, v2(sx, -INN), 1, s_out);
            b.sig(l, v2(-i, zin), 1, s_out);
            b.sig(l, v2(xin, zin), 1, s_out);
            b.sig(l, v2(cx, -OUT), -1, s_cout);
            b.sig(l, v2(LANE_MAIN, -OUT), -1, s_cout);
            b.sig(l, v2(LANE_MAIN, LANE_MAIN), -1, s_cout);
            b.sig(l, v2(hx, LANE_MAIN), 1, s_cout);
            b.sig(l, v2(hx, INN), 1, s_h2);
            b.sig(l, v2(xx, INN), 1, s_h2);
            b.sig(l, v2(xx, -LANE_MAIN), -1, s_x1);
            b.sig(l, v2(LANE_MAIN, -LANE_MAIN), -1, s_x1);
            b.sig(l, v2(LANE_MAIN, OUT), -1, s_r);
            b.sig(l, v2(-21.0, 64.0), 1, s_a);
            b.slow(l, v2(S_X, R2_Z - 5.0), v2(sx, -LOOP_Z + 6.0), 2.1);
            b.slow(l, v2(xin, R2_Z - 4.0), v2(cx, -LOOP_Z + 6.0), 1.9);
            b.slow(l, v2(hx, HILL_Z0 + HILL_RAMP + HILL_TOP - 2.0), v2(hx, LOOP_Z - 6.0), 3.4);
            b.slow(l, v2(xx, XING_Z + 5.0), v2(xx, XING_Z - 5.0), 2.6);
            Some(b.finish(id, START, WEST, true))
        }
        9 => {
            let o = LOOP_X + ol;
            let lsx = c.ls_exit.x;
            let ls_road = &c.roads[c.idx_ls];
            let ls_mid: Vec<V2> =
                ls_road.pts.iter().copied().filter(|p| p.z < -9.5 && p.z > -LOOP_Z + 12.0).collect();
            let ls_mid = bias_inside(&ls_mid, spec, HW_LS);
            let xin_s = LS_X - 0.7;
            let mut w = depart.to_vec();
            w.extend_from_slice(&[
                (-o, outz, r_loop),
                (-o, -outz, r_loop),
                (xr, -outz, rr),
                (lo, -lo, rl),
                (xin_s, -lo, rl),
                (xin_s, -9.5, 0.0),
            ]);
            let p1 = rp(&w);
            let c_road = &c.roads[c.idx_lcrank];
            let (a_off, cw, b_off) = crank_points(&c_road.pts, HW_LCRANK, spec);
            let cx = c.lcrank_exit.x;
            // Entering by a left turn: the entry line is on the right-hand side of the road.
            let xin = LCRANK_X + a_off;
            let xout = cx + b_off;
            let p2 = rp(&[
                (lsx, -LOOP_Z + 12.0, 0.0),
                (lsx + 0.6, -LOOP_Z + 1.2, rl),
                (lo, -LOOP_Z + 1.2, rl),
                (lo, -lo, rl),
                (xin, -lo, rl),
                cw[0],
                cw[1],
                (xout, -LOOP_Z + 16.0, 12.0),
                (cx + 0.6, -LOOP_Z + 9.0, 12.0),
                (cx + 0.6, -LOOP_Z + 1.2, rl),
                (lo, -LOOP_Z + 1.2, rl),
                (LANE_MAIN, 30.0, 40.0),
                (LANE_MAIN, OUT, rr),
                (-17.0, OUT, 14.0),
                (-29.0, APRON_Z, 14.0),
                (-43.5, APRON_Z, 0.0),
            ]);
            let l = b.leg(join(&[p1, ls_mid, p2]), false);
            b.reach("depart", l, v2(-22.0, OUT));
            let s_in = b.s(l, v2(xin_s, -8.0));
            b.step("exam_to_s_l", l, Goal::Reach(s_in));
            let s_out = b.s_from(l, v2(lsx, -LOOP_Z + 13.0), s_in);
            b.step("exam_s", l, Goal::Reach(s_out));
            let s_cin = b.s_from(l, v2(xin, -10.0), s_out);
            b.step("exam_to_crank_l", l, Goal::Reach(s_cin));
            let s_cout = b.s_from(l, v2(xout, -LOOP_Z + 14.0), s_cin);
            b.step("exam_crank", l, Goal::Reach(s_cout));
            let s_sig = b.s_from(l, v2(LANE_MAIN, 14.0), s_cout);
            b.step("exam_signal_l", l, Goal::Reach(s_sig));
            let s_a = b.s_from(l, v2(-14.0, OUT), s_sig);
            b.step("exam_return", l, Goal::Reach(s_a));
            let z0 = b.s_from(l, v2(-33.0, APRON_Z), s_a);
            let z1 = b.s_from(l, v2(-42.0, APRON_Z), s_a);
            b.step("stop_goal", l, Goal::StopZone(z0, z1));
            b.park(l);
            b.sig(l, merge_pt, -1, 0.0);
            b.sig(l, v2(xr, -outz), -1, 0.0);
            b.sig(l, v2(lo, -lo), 1, 0.0);
            b.sig(l, v2(xin_s, -lo), 1, 0.0);
            b.sig(l, v2(lsx, -INN), 1, s_out);
            b.sig(l, v2(lo, -INN), 1, s_out);
            b.sig(l, v2(lo, -lo), 1, s_out);
            b.sig(l, v2(xin, -lo), 1, s_out);
            b.sig(l, v2(cx, -INN), 1, s_cout);
            b.sig(l, v2(lo, -INN), 1, s_cout);
            b.sig(l, v2(LANE_MAIN, OUT), -1, s_sig);
            b.sig(l, v2(-23.0, 64.0), 1, s_a);
            b.slow(l, v2(xin_s, -4.0), v2(lsx, -LOOP_Z + 6.0), 2.3);
            b.slow(l, v2(xin, -4.0), v2(cx, -LOOP_Z + 6.0), 2.0);
            Some(b.finish(id, START, WEST, true))
        }
        _ => None,
    }
}

// ---------------------------------------------------------------------------------------
// Cabin controls shared by the player and the demonstration driver

/// Notices shown when a control is refused: (id, i18n key).
pub const NOTICES: [&str; 6] = ["", "need_brake", "need_p", "need_stop", "need_engine", "belt_first"];

/// Traffic-light state for the two signal groups: 0 = green, 1 = yellow, 2 = red.
pub fn light_state(t: f32) -> [u8; 2] {
    let c = t.rem_euclid(34.0);
    let g0 = if c < 12.0 { 0 } else if c < 15.0 { 1 } else { 2 };
    let g1 = if c < 17.0 { 2 } else if c < 29.0 { 0 } else if c < 32.0 { 1 } else { 2 };
    [g0, g1]
}

#[derive(Clone, Copy, Debug)]
pub struct Cabin {
    pub belt: bool,
    /// +1 = left indicator, -1 = right, 0 = off.
    pub signal: i8,
    pub hazard: bool,
    pub lights: bool,
    pub horn: f32,
    /// Last refusal notice and its age.
    pub notice: u8,
    pub notice_age: f32,
    pub blink: f32,
    /// Warning lights and siren of an emergency vehicle.
    pub beacon: bool,
    /// Helicopter rotors: speed as a share of full speed, and the turning angle.
    pub rotor: f32,
    pub rotor_ang: f32,
    armed: bool,
}

impl Cabin {
    pub fn new() -> Cabin {
        Cabin { belt: false, signal: 0, hazard: false, lights: false, horn: 0.0, notice: 0, notice_age: 9.0, blink: 0.0, beacon: false, rotor: 0.0, rotor_ang: 0.0, armed: false }
    }

    fn refuse(&mut self, n: u8) {
        self.notice = n;
        self.notice_age = 0.0;
    }

    /// Apply a control command. `brake` is the current brake pedal position.
    pub fn command(&mut self, veh: &mut Vehicle, c: u8, arg: i32, brake: f32) {
        let slow = veh.speed.abs() < 0.5;
        match c {
            cmd::ENGINE => {
                if veh.engine_on {
                    if !slow {
                        self.refuse(3);
                    } else if veh.ctl.gear != Gear::P {
                        self.refuse(2);
                    } else {
                        veh.engine_on = false;
                    }
                } else if veh.ctl.gear != Gear::P && veh.ctl.gear != Gear::N {
                    self.refuse(2);
                } else if brake < 0.3 {
                    self.refuse(1);
                } else {
                    veh.engine_on = true;
                }
            }
            cmd::GEAR => {
                let g = Gear::from_u8(arg.clamp(0, 3) as u8);
                let cur = veh.ctl.gear;
                if g == cur {
                    return;
                }
                if !veh.engine_on && g != Gear::N && cur != Gear::N {
                    self.refuse(4);
                } else if cur == Gear::P && brake < 0.3 {
                    self.refuse(1);
                } else if (g != Gear::N && cur != Gear::N || g == Gear::P) && !slow {
                    self.refuse(3);
                } else if (g == Gear::P || g == Gear::R) && veh.speed > 0.5 || g == Gear::D && veh.speed < -0.5 {
                    self.refuse(3);
                } else {
                    veh.ctl.gear = g;
                }
            }
            cmd::PBRAKE => veh.ctl.pbrake = !veh.ctl.pbrake,
            cmd::SIGNAL => {
                let d = arg.clamp(-1, 1) as i8;
                self.signal = if d == self.signal { 0 } else { d };
                self.armed = false;
                self.hazard = false;
            }
            cmd::HAZARD => {
                self.hazard = !self.hazard;
                self.signal = 0;
            }
            cmd::BELT => self.belt = !self.belt,
            cmd::LIGHTS => self.lights = !self.lights,
            cmd::HORN => self.horn = 0.35,
            _ => {}
        }
    }

    pub fn update(&mut self, veh: &Vehicle, spec: &Spec, dt: f32) {
        self.notice_age += dt;
        self.horn = (self.horn - dt).max(0.0);
        if self.signal != 0 || self.hazard {
            self.blink = (self.blink + dt * 1.4) % 1.0;
        } else {
            self.blink = 0.0;
        }
        // Self-cancelling indicator: armed once the wheel is turned towards the signal,
        // cancelled when it comes back.
        if self.signal != 0 {
            let st = veh.steer_angle / spec.max_steer * self.signal as f32;
            if st > 0.3 {
                self.armed = true;
            } else if self.armed && st < 0.08 {
                self.signal = 0;
                self.armed = false;
            }
        }
    }

    /// True while the indicator lamps are lit.
    pub fn blink_on(&self) -> bool {
        self.blink < 0.5
    }
}

// ---------------------------------------------------------------------------------------
// Running a lesson: progress and scoring

pub struct Env<'a> {
    pub veh: &'a Vehicle,
    pub spec: &'a Spec,
    pub belt: bool,
    pub signal: i8,
    pub lights: [u8; 2],
    pub hits: &'a [crate::physics::HitEvent],
    /// The pedestrians, for the demonstration driver to give way to.
    pub peds: Option<&'a Peds>,
    /// 1: moving over a crosswalk without giving way; 2: knocked someone down.
    pub ped: u8,
}

pub struct Run {
    pub lesson: Lesson,
    pub step: usize,
    pub step_age: f32,
    pub leg: usize,
    /// Progress of the rear axle along the current leg and its lateral offset (+ = left).
    pub s: f32,
    pub lat: f32,
    pub score: i32,
    pub time: f32,
    pub done: bool,
    pub failed: bool,
    pub fail_ev: u8,
    /// Deductions so far: (event, points).
    pub log: Vec<(u8, i32)>,
    /// Where each logged event happened (rear axle position).
    pub log_pos: Vec<V2>,
    pos: V2,
    pub last_ev: u8,
    pub ev_age: f32,
    pub offroute: bool,
    pub stop_i: usize,
    pub stop_ok: bool,
    pub sig_i: usize,
    sig_seen: bool,
    off_state: u8,
    off_dist: f32,
    on_timer: f32,
    hit_cool: f32,
    ped_flag: bool,
    speed_cool: f32,
    belt_flag: bool,
    s_max: f32,
    roll_stage: u8,
    hold: f32,
    offroute_t: f32,
    fresh: bool,
}

impl Run {
    pub fn new(lesson: Lesson) -> Run {
        Run {
            lesson,
            step: 0,
            step_age: 0.0,
            leg: 0,
            s: 0.0,
            lat: 0.0,
            score: 100,
            time: 0.0,
            done: false,
            failed: false,
            fail_ev: 0,
            log: Vec::new(),
            log_pos: Vec::new(),
            pos: v2(0.0, 0.0),
            last_ev: 0,
            ev_age: 99.0,
            offroute: false,
            stop_i: 0,
            stop_ok: false,
            sig_i: 0,
            sig_seen: false,
            off_state: 0,
            off_dist: 0.0,
            on_timer: 0.0,
            hit_cool: 0.0,
            ped_flag: false,
            speed_cool: 0.0,
            belt_flag: false,
            s_max: 0.0,
            roll_stage: 0,
            hold: 0.0,
            offroute_t: 0.0,
            fresh: true,
        }
    }

    pub fn passed(&self) -> bool {
        self.done && !self.failed && self.score >= PASS_SCORE
    }

    fn event(&mut self, ev: u8) {
        let (_, pts, fatal) = EVENTS[ev as usize];
        self.score = (self.score + pts).max(0);
        if pts != 0 || fatal {
            self.log.push((ev, pts));
            self.log_pos.push(self.pos);
        }
        self.last_ev = ev;
        self.ev_age = 0.0;
        if fatal {
            self.failed = true;
            self.fail_ev = ev;
        }
    }

    pub fn current(&self) -> Option<&Step> {
        self.lesson.steps.get(self.step)
    }

    /// Distance along the route to the current goal (0 for control steps).
    pub fn dist_to_goal(&self, spec: &Spec) -> f32 {
        let Some(st) = self.current() else { return 0.0 };
        let leg = &self.lesson.legs[st.leg];
        let m = if leg.reverse { self.s } else { self.s + spec.rear_z - spec.front };
        match st.goal {
            Goal::Reach(t) => (t - self.s).max(0.0),
            // Past the far end of the box the value turns negative: the overshoot in metres.
            Goal::StopZone(a, b) => {
                if m > b {
                    b - m
                } else {
                    ((a + b) * 0.5 - m).max(0.0)
                }
            }
            _ => 0.0,
        }
    }

    /// Stop-zone marker for the current step: (centre, direction of travel, half length, reverse).
    pub fn zone_marker(&self) -> Option<(V2, V2, f32, bool)> {
        let st = self.current()?;
        if let Goal::StopZone(a, b) = st.goal {
            let leg = &self.lesson.legs[st.leg];
            let (p, d) = leg.at((a + b) * 0.5);
            return Some((p, d, (b - a) * 0.5, leg.reverse));
        }
        None
    }

    pub fn update(&mut self, e: &Env, dt: f32) {
        if self.done || self.failed {
            return;
        }
        self.time += dt;
        self.ev_age += dt;
        self.step_age += dt;
        let veh = e.veh;
        let spec = e.spec;
        let Some(st) = self.lesson.steps.get(self.step).copied() else {
            self.done = true;
            return;
        };
        let rear = veh.design_point(spec, v3(0.0, 0.0, spec.rear_z)).xz();
        self.pos = rear;
        if st.leg != self.leg || self.fresh {
            self.leg = st.leg;
            self.fresh = false;
            self.s = self.lesson.legs[self.leg].project(rear, 0.0, 40.0).0;
            self.s_max = self.s;
            self.roll_stage = 0;
        }
        let leg = &self.lesson.legs[self.leg];
        let (mut s, mut lat) = leg.project(rear, self.s - 3.0, self.s + 8.0 + veh.speed.abs());
        if leg.at(s).0.dist(rear) > 7.0 {
            let r = leg.project(rear, self.s - 25.0, self.s + 70.0);
            s = r.0;
            lat = r.1;
        }
        let reverse = leg.reverse;
        let off_dist = leg.at(s).0.dist(rear);
        self.s = s;
        self.lat = lat;
        let front_s = s + spec.rear_z - spec.front;
        let v = veh.speed;
        let stopped = v.abs() < 0.15;

        // --- Wheels leaving the road.
        let mut worst = 0u8;
        for w in &veh.wheels {
            if w.contact {
                match w.surf {
                    Surf::Curb => worst = worst.max(1),
                    Surf::Grass | Surf::Sidewalk => worst = worst.max(2),
                    Surf::Road => {}
                }
            }
        }
        if worst > self.off_state {
            self.event(if worst == 1 { EV_KERB } else { EV_OFFROAD });
            self.off_state = worst;
        }
        if worst == 2 {
            self.off_dist += v.abs() * dt;
            if self.off_dist > 5.0 {
                self.event(EV_OFFCOURSE);
            }
        }
        if worst == 0 {
            self.on_timer += dt;
            if self.on_timer > 0.6 {
                self.off_state = 0;
                self.off_dist = 0.0;
            }
        } else {
            self.on_timer = 0.0;
        }

        // --- Contacts.
        self.hit_cool -= dt;
        for h in e.hits {
            if self.hit_cool <= 0.0 {
                let light = matches!(h.kind, Obstacle::Pole | Obstacle::Cone);
                if !light && h.speed > 1.2 {
                    self.event(EV_CRASH);
                } else {
                    self.event(EV_POLE);
                }
                self.hit_cool = 1.5;
            }
        }
        if veh.is_upset() {
            self.event(EV_UPSET);
        }

        // --- Pedestrians.
        if e.ped & 2 != 0 {
            self.event(EV_PEDHIT);
        } else if e.ped & 1 != 0 && !self.ped_flag {
            self.event(EV_PEDESTRIAN);
        }
        self.ped_flag = e.ped & 1 != 0;

        // --- Stop lines.
        while let Some(r) = self.lesson.stops.get(self.stop_i).copied() {
            if r.leg < self.leg {
                self.stop_i += 1;
                self.stop_ok = false;
                continue;
            }
            if r.leg > self.leg || reverse {
                break;
            }
            let d = r.s - front_s;
            if d <= 3.0 && d >= -0.3 && stopped {
                self.stop_ok = true;
            }
            if d < -0.8 {
                match r.kind {
                    0 | 3 => {
                        if !self.stop_ok {
                            self.event(EV_NOSTOP);
                        }
                    }
                    k => {
                        if e.lights[(k - 1) as usize & 1] == 2 {
                            self.event(EV_REDLIGHT);
                        }
                    }
                }
                self.stop_i += 1;
                self.stop_ok = false;
                continue;
            }
            break;
        }

        // --- Speed limit.
        self.speed_cool -= dt;
        if v.abs() > SPEED_LIMIT + 1.4 && self.speed_cool <= 0.0 {
            self.event(EV_SPEED);
            self.speed_cool = 8.0;
        }

        // --- Indicators before turns.
        while let Some(r) = self.lesson.sigs.get(self.sig_i).copied() {
            if r.leg < self.leg {
                self.sig_i += 1;
                self.sig_seen = false;
                continue;
            }
            if r.leg > self.leg {
                break;
            }
            let d = r.s - s;
            if d < 32.0 && d > -1.0 && e.signal == r.dir {
                self.sig_seen = true;
            }
            if d < -1.0 {
                if !self.sig_seen {
                    self.event(EV_NOSIGNAL);
                }
                self.sig_i += 1;
                self.sig_seen = false;
                continue;
            }
            break;
        }

        // --- Seat belt.
        if !e.belt && v.abs() > 1.0 && !self.belt_flag {
            self.event(EV_BELT);
            self.belt_flag = true;
        }

        // --- Rolling back in D.
        if !reverse {
            if s > self.s_max {
                self.s_max = s;
                self.roll_stage = 0;
            }
            let back = self.s_max - s;
            // Any gear but reverse: slipping into N on the slope is still rolling back.
            if veh.ctl.gear != Gear::R && v < -0.05 {
                if back > 0.35 && self.roll_stage == 0 {
                    self.event(EV_ROLLBACK);
                    self.roll_stage = 1;
                }
                if back > 1.2 && self.roll_stage == 1 {
                    self.event(EV_ROLLBACK2);
                    self.roll_stage = 2;
                }
            }
        }

        // --- Wandering away from the route (a hint, no deduction).
        if off_dist > 7.0 {
            self.offroute_t += dt;
            if self.offroute_t > 2.0 && !self.offroute {
                self.offroute = true;
                self.event(EV_OFFROUTE);
            }
        } else {
            self.offroute_t = 0.0;
            self.offroute = false;
        }
        if self.failed {
            return;
        }

        // --- Step goal.
        let gear = veh.ctl.gear;
        let measure = if reverse { s } else { front_s };
        let (ok, dwell) = match st.goal {
            Goal::Belt => (e.belt, 0.0),
            // The lightest press of the touch pedal reads 0.3.
            Goal::BrakeHeld => (veh.ctl.brake > 0.25, 0.4),
            Goal::EngineOn => (veh.engine_on, 0.0),
            Goal::EngineOff => (!veh.engine_on, 0.0),
            Goal::GearD => (gear == Gear::D, 0.0),
            Goal::GearR => (gear == Gear::R, 0.0),
            Goal::GearP => (gear == Gear::P, 0.0),
            Goal::PbrakeOff => (!veh.ctl.pbrake, 0.0),
            Goal::PbrakeOn => (veh.ctl.pbrake && stopped, 0.0),
            Goal::SignalR => (e.signal == -1, 0.0),
            Goal::Reach(t) => (s >= t, 0.0),
            Goal::StopZone(a, b) => (stopped && measure >= a && measure <= b && (!reverse || lat.abs() < 0.7), 0.4),
            Goal::Hold(t) => (stopped, t),
            Goal::Park => (stopped && gear == Gear::P && veh.ctl.pbrake, 0.0),
        };
        if ok {
            self.hold += dt;
        } else {
            self.hold = 0.0;
        }
        if ok && self.hold >= dwell {
            self.step += 1;
            self.step_age = 0.0;
            self.hold = 0.0;
            if self.step >= self.lesson.steps.len() {
                self.done = true;
            }
        }
    }
}

// ---------------------------------------------------------------------------------------
// Demonstration driver

#[derive(Clone, Copy, Default, Debug)]
pub struct AutoOut {
    /// + = left.
    pub steer: f32,
    pub throttle: f32,
    pub brake: f32,
    pub cmd: u8,
    pub arg: i32,
}

pub struct Auto {
    last_step: usize,
    t: f32,
    cool: f32,
    launch: f32,
    dwell: f32,
    last_stop: usize,
    sig_off: f32,
}

impl Auto {
    pub fn new() -> Auto {
        Auto { last_step: usize::MAX, t: 0.0, cool: 0.0, launch: 0.0, dwell: 0.0, last_stop: usize::MAX, sig_off: 0.0 }
    }

    fn command(&mut self, out: &mut AutoOut, c: u8, arg: i32) {
        if self.cool <= 0.0 && out.cmd == 0 {
            out.cmd = c;
            out.arg = arg;
            self.cool = 0.55;
        }
    }

    pub fn drive(&mut self, run: &Run, e: &Env, dt: f32) -> AutoOut {
        let mut out = AutoOut::default();
        let veh = e.veh;
        let spec = e.spec;
        self.cool -= dt;
        let Some(st) = run.current().copied() else {
            out.brake = 0.6;
            return out;
        };
        if run.step != self.last_step {
            self.last_step = run.step;
            self.t = 0.0;
        }
        self.t += dt;
        if run.done || run.failed || st.leg != run.leg {
            out.brake = 0.7;
            return out;
        }
        let ready = self.t > 0.7;
        let gear = veh.ctl.gear;
        let hold = 0.8;
        match st.goal {
            Goal::Belt => {
                if ready && !e.belt {
                    self.command(&mut out, cmd::BELT, 0);
                }
                return out;
            }
            Goal::BrakeHeld => {
                out.brake = hold;
                return out;
            }
            Goal::EngineOn | Goal::EngineOff => {
                out.brake = hold;
                if ready && veh.engine_on != (st.goal == Goal::EngineOn) {
                    self.command(&mut out, cmd::ENGINE, 0);
                }
                return out;
            }
            Goal::GearD | Goal::GearR | Goal::GearP => {
                out.brake = hold;
                let g = match st.goal {
                    Goal::GearD => Gear::D,
                    Goal::GearR => Gear::R,
                    _ => Gear::P,
                };
                if ready && gear != g {
                    self.command(&mut out, cmd::GEAR, g as i32);
                }
                return out;
            }
            Goal::PbrakeOff | Goal::PbrakeOn => {
                out.brake = hold;
                if ready && veh.ctl.pbrake != (st.goal == Goal::PbrakeOn) {
                    self.command(&mut out, cmd::PBRAKE, 0);
                }
                return out;
            }
            Goal::SignalR => {
                out.brake = hold;
                if ready && e.signal != -1 {
                    self.command(&mut out, cmd::SIGNAL, -1);
                }
                return out;
            }
            Goal::Park => {
                out.brake = hold;
                if ready {
                    if gear != Gear::P {
                        self.command(&mut out, cmd::GEAR, 0);
                    } else if !veh.ctl.pbrake {
                        self.command(&mut out, cmd::PBRAKE, 0);
                    }
                }
                return out;
            }
            Goal::Hold(_) => {
                out.brake = 0.7;
                return out;
            }
            Goal::Reach(_) | Goal::StopZone(..) => {}
        }

        // --- Driving.
        let leg = &run.lesson.legs[run.leg];
        let dir = if leg.reverse { -1.0 } else { 1.0 };
        let v = veh.speed * dir;
        let s = run.s;
        let front_s = s + spec.rear_z - spec.front;
        let measure = if leg.reverse { s } else { front_s };

        // Steering: curvature feed-forward plus heading and lateral feedback on the rear axle.
        let lam = 1.5 / spec.wheelbase.max(2.0);
        let (_, d) = leg.at(s);
        let travel_yaw = if leg.reverse { veh.yaw() + PI } else { veh.yaw() };
        let e_psi = wrap_angle(d.yaw() - travel_yaw);
        let kappa = leg.kappa_at(s + v.max(0.0) * 0.25 + 0.15 * spec.wheelbase);
        let u = kappa + 2.0 * lam * e_psi - lam * lam * run.lat;
        out.steer = clamp(dir * (spec.wheelbase * u).atan() / spec.max_steer, -1.0, 1.0);

        // Preconditions.
        if !e.belt {
            out.brake = hold;
            self.command(&mut out, cmd::BELT, 0);
            return out;
        }
        if !veh.engine_on {
            out.brake = hold;
            self.command(&mut out, cmd::ENGINE, 0);
            return out;
        }
        let want = if leg.reverse { Gear::R } else { Gear::D };
        if gear != want {
            out.brake = 0.9;
            if veh.speed.abs() < 0.1 {
                self.command(&mut out, cmd::GEAR, want as i32);
            }
            return out;
        }

        // Indicators.
        let mut want_sig = 0i8;
        if let Some(r) = run.lesson.sigs.get(run.sig_i) {
            if r.leg == run.leg && r.s - s < 30.0 {
                want_sig = r.dir;
            }
        }
        if want_sig != 0 {
            self.sig_off = 0.0;
            if e.signal != want_sig {
                self.command(&mut out, cmd::SIGNAL, want_sig as i32);
            }
        } else if e.signal != 0 {
            self.sig_off += dt;
            if self.sig_off > 2.0 {
                self.command(&mut out, cmd::SIGNAL, e.signal as i32);
            }
        }

        // Target speed.
        let mut vt = leg.vmax_at(s + v.max(0.0) * 0.5);
        let mut stop_d = leg.len() - 0.4 - s;
        if let Goal::StopZone(a, b) = st.goal {
            stop_d = stop_d.min((a + b) * 0.5 - measure);
        }
        if run.stop_i != self.last_stop {
            self.last_stop = run.stop_i;
            self.dwell = 0.0;
        }
        if let Some(r) = run.lesson.stops.get(run.stop_i) {
            if r.leg == run.leg && !leg.reverse {
                let dl = r.s - 0.8 - front_s;
                let must = match r.kind {
                    0 | 3 => !run.stop_ok || self.dwell < 0.9,
                    k => {
                        let l = e.lights[(k - 1) as usize & 1];
                        l == 2 || (l == 1 && dl > v * v / (2.0 * 2.2))
                    }
                };
                if must && dl > -0.6 {
                    stop_d = stop_d.min(dl.max(0.0));
                    if v.abs() < 0.15 && dl < 2.2 {
                        self.dwell += dt;
                    }
                }
            }
        }
        // Give way at crosswalks: stop short of one where someone is crossing or about to.
        if let Some(peds) = e.peds {
            let hw = spec.half_width() + 0.3;
            for r in run.lesson.cws.iter().filter(|r| r.leg == run.leg && !leg.reverse) {
                let dl = r.s - 1.0 - front_s;
                if dl < -0.6 || dl > 45.0 {
                    continue;
                }
                if peds.must_yield(r.idx, r.o - hw, r.o + hw, true) {
                    stop_d = stop_d.min(dl.max(0.0));
                }
            }
        }
        if stop_d < 60.0 {
            vt = vt.min((2.0 * 0.9 * (stop_d - 0.1).max(0.0)).sqrt());
            if stop_d < 0.12 {
                vt = 0.0;
            }
        }

        // Moving off with the parking brake on: take up the drive first.
        if veh.ctl.pbrake {
            if vt > 0.2 {
                out.throttle = 0.3;
                self.launch += dt;
                if self.launch > 0.5 {
                    self.command(&mut out, cmd::PBRAKE, 0);
                }
            } else {
                out.brake = 0.6;
            }
            return out;
        }
        self.launch = 0.0;

        if vt <= 0.01 {
            out.brake = if v > 0.6 { 0.8 } else { 0.5 };
        } else {
            let err = vt - v;
            if err > 0.1 {
                out.throttle = clamp(0.3 * err, 0.0, 0.7);
            } else if err < -0.15 {
                out.brake = clamp(-0.4 * err, 0.0, 0.9);
            }
        }
        out
    }
}

/// Outcome of an unattended demonstration run (used by tests and the debug map).
pub struct DemoResult {
    pub run: Run,
    /// (origin, yaw, lateral error, steering command, speed)
    pub trace: Vec<(V2, f32, f32, f32, f32)>,
}

pub fn run_demo(id: usize, spec_idx: usize, max_time: f32, light_offset: f32) -> Option<DemoResult> {
    let c = Course::build();
    let specs = crate::vehicle::specs();
    let spec = &specs[spec_idx];
    let lesson = build_lesson(id, spec, &c)?;
    let mut veh = Vehicle::new(spec_idx, spec, lesson.start, lesson.start_yaw, &c);
    let mut cabin = Cabin::new();
    if !lesson.cold {
        veh.engine_on = true;
        cabin.belt = true;
    }
    let mut run = Run::new(lesson);
    let mut auto = Auto::new();
    let mut peds = Peds::new(&c);
    let dt = 1.0 / 60.0;
    let mut t = 0.0;
    let mut trace = Vec::new();
    let mut k = 0;
    while t < max_time && !run.done && !run.failed {
        let lights = light_state(t + light_offset);
        let hits = std::mem::take(&mut veh.hits);
        let body = crate::physics::footprint(spec, veh.pos, veh.rot);
        let knocked = peds.step(dt, t + light_offset, &[Car { body, vel: veh.vel.xz() }]);
        let ped = if !knocked.is_empty() { 2 } else if peds.violation(&body, veh.speed.abs()) { 1 } else { 0 };
        {
            let env = Env { veh: &veh, spec, belt: cabin.belt, signal: cabin.signal, lights, hits: &hits, peds: Some(&peds), ped };
            run.update(&env, dt);
        }
        let out = {
            let env = Env { veh: &veh, spec, belt: cabin.belt, signal: cabin.signal, lights, hits: &[], peds: Some(&peds), ped: 0 };
            auto.drive(&run, &env, dt)
        };
        veh.ctl.steer = out.steer;
        veh.ctl.throttle = out.throttle;
        veh.ctl.brake = out.brake;
        if out.cmd != 0 {
            cabin.command(&mut veh, out.cmd, out.arg, out.brake);
        }
        veh.step(spec, &c, &[], dt);
        veh.pushes.clear();
        cabin.update(&veh, spec, dt);
        if k % 6 == 0 {
            trace.push((veh.origin(spec), veh.yaw(), run.lat, out.steer, veh.speed));
        }
        k += 1;
        t += dt;
    }
    Some(DemoResult { run, trace })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::vehicle::specs;

    #[test]
    fn demo_driver_completes_every_lesson_cleanly() {
        let specs = specs();
        let mut bad = Vec::new();
        for (si, spec) in specs.iter().enumerate() {
            for id in 0..LESSON_KEYS.len() {
                for off in [0.0f32, 9.0, 21.0] {
                    let Some(r) = run_demo(id, si, 900.0, off) else { continue };
                    let run = &r.run;
                    let msg = format!(
                        "{:8} {:9} off {:4.0}: done={} failed={} score={} time={:5.1}s step={}/{} log={:?}",
                        spec.key,
                        LESSON_KEYS[id],
                        off,
                        run.done,
                        run.failed,
                        run.score,
                        run.time,
                        run.step,
                        run.lesson.steps.len(),
                        run.log
                            .iter()
                            .zip(&run.log_pos)
                            .map(|((e, _), p)| format!("{}@({:.1},{:.1})", EVENTS[*e as usize].0, p.x, p.z))
                            .collect::<Vec<_>>()
                    );
                    println!("{msg}");
                    if !(run.done && !run.failed && run.score == 100) {
                        bad.push(msg);
                    }
                    if id != 6 && id != 9 {
                        break;
                    }
                }
            }
        }
        assert!(bad.is_empty(), "lessons not completed cleanly:\n{}", bad.join("\n"));
    }
}
