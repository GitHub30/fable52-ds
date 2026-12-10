//! Pedestrians who cross at the crosswalks, and the rule that drivers give way to them.
//!
//! Each pedestrian belongs to one crosswalk and goes round a small loop: wait at the kerb,
//! cross, step back from the far kerb and linger, return to the kerb and wait to cross back.
//! At signals they cross while the traffic on that road has red; elsewhere they wait a moment
//! to show they mean to cross and step out once no vehicle is too close to stop for them.
//!
//! A driver must not pass over a crosswalk while someone is crossing it towards or in front of
//! the vehicle, or has been waiting at the kerb to cross where there is no signal.

use crate::course::{Course, Crosswalk, Obb, CROSSWALK_HD};
use crate::math::*;

/// Walking speed range (m/s).
const WALK: (f32, f32) = (1.15, 1.5);
/// A waiting pedestrian has shown they mean to cross after this long at the kerb.
pub const INTENT: f32 = 1.8;
/// How far from the road edge a pedestrian waits and lingers.
const KERB: f32 = 0.9;
const LINGER: f32 = 3.2;
/// Braking a driver is expected to manage when someone steps out (m/s²).
const FAIR_DECEL: f32 = 3.0;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum State {
    /// At the kerb, waiting to cross.
    Wait,
    /// On the crosswalk.
    Cross,
    /// Walking away from the far kerb to linger there.
    Away,
    /// Lingering away from the kerb.
    Linger,
    /// Walking back to the kerb.
    Back,
    /// Knocked down by a vehicle.
    Down,
}

#[derive(Clone, Copy, Debug)]
pub struct Ped {
    pub cw: usize,
    /// Position across the road (along the crosswalk) and along the traffic.
    pub o: f32,
    pub a: f32,
    /// Direction of the next or current crossing along the crosswalk: +1 or -1.
    pub dir: f32,
    pub state: State,
    pub t: f32,
    /// How long to linger next time.
    pub linger: f32,
    pub pace: f32,
    pub speed: f32,
    pub phase: f32,
    pub yaw: f32,
    pub shirt: [f32; 3],
    /// Height of the figure (scale).
    pub size: f32,
    /// After being knocked down: which way they fell.
    pub fall: f32,
    seed: u32,
}

/// A vehicle as the pedestrians see it.
#[derive(Clone, Copy, Debug)]
pub struct Car {
    pub body: Obb,
    /// Velocity on the ground.
    pub vel: V2,
}

impl Car {
    fn speed(&self) -> f32 {
        self.vel.len()
    }
}

pub struct Peds {
    pub crossings: Vec<Crosswalk>,
    pub list: Vec<Ped>,
    start: Vec<Ped>,
}

const SHIRTS: [[f32; 3]; 8] = [
    [0.85, 0.22, 0.2],
    [0.95, 0.95, 0.95],
    [0.2, 0.45, 0.8],
    [0.95, 0.75, 0.2],
    [0.35, 0.6, 0.35],
    [0.5, 0.3, 0.6],
    [0.15, 0.17, 0.2],
    [0.95, 0.55, 0.65],
];

fn hash(n: u32) -> f32 {
    let mut x = n.wrapping_mul(0x9e37_79b9) ^ 0x85eb_ca6b;
    x ^= x >> 15;
    x = x.wrapping_mul(0x2c1b_3c6d);
    x ^= x >> 12;
    (x & 0xff_ffff) as f32 / 16_777_216.0
}

/// Whether a pedestrian may start across a signalled crosswalk: the traffic on that road has
/// red with enough of it left to get across.
pub fn walk_light(group: i8, light_t: f32) -> bool {
    let c = light_t.rem_euclid(34.0);
    match group {
        // Group 0 has red from 15 s to 34 s of the cycle, group 1 from 32 s to 17 s; a
        // crossing takes up to about 8 s.
        0 => (15.5..24.5).contains(&c),
        1 => c >= 32.5 || c < 7.5,
        _ => true,
    }
}

impl Peds {
    pub fn new(c: &Course) -> Peds {
        let mut list = Vec::new();
        for (i, cw) in c.crosswalks.iter().enumerate() {
            // Two on each crosswalk, one on either side.
            let n = 2;
            for k in 0..n {
                let seed = (i * 31 + k * 7) as u32 + 1;
                let dir = if k % 2 == 0 { 1.0 } else { -1.0 };
                let mut p = Ped {
                    cw: i,
                    o: -dir * (cw.half + LINGER),
                    a: (hash(seed) - 0.5) * 1.6,
                    // Lingering on the side they last crossed to.
                    dir: -dir,
                    state: State::Linger,
                    t: 0.0,
                    linger: 2.0 + 9.0 * hash(seed + 1),
                    pace: WALK.0 + (WALK.1 - WALK.0) * hash(seed + 2),
                    speed: 0.0,
                    phase: hash(seed + 3) * TAU,
                    yaw: 0.0,
                    shirt: SHIRTS[(hash(seed + 4) * 8.0) as usize % 8],
                    size: 0.92 + 0.14 * hash(seed + 5),
                    fall: 1.0,
                    seed,
                };
                p.yaw = cw.f().yaw();
                list.push(p);
            }
        }
        Peds { crossings: c.crosswalks.clone(), start: list.clone(), list }
    }

    pub fn reset(&mut self) {
        self.list = self.start.clone();
    }

    /// Ground position of a pedestrian.
    pub fn pos(&self, p: &Ped) -> V2 {
        let cw = &self.crossings[p.cw];
        let f = cw.f();
        cw.p + f.left() * p.o + f * p.a
    }

    /// Advances everyone. Returns the indices of vehicles that knocked someone down.
    pub fn step(&mut self, dt: f32, light_t: f32, cars: &[Car]) -> Vec<usize> {
        let mut hits = Vec::new();
        for k in 0..self.list.len() {
            let mut p = self.list[k];
            let cw = self.crossings[p.cw];
            let edge = cw.half + 0.2;
            let pos = self.pos(&p);
            p.t += dt;

            // Struck by a moving vehicle.
            if p.state != State::Down {
                for (ci, c) in cars.iter().enumerate() {
                    let mut b = c.body;
                    b.hu += 0.25;
                    b.hw += 0.25;
                    if c.speed() > 0.6 && b.contains(pos) {
                        p.state = State::Down;
                        p.t = 0.0;
                        p.fall = if (pos - b.c).dot(b.ax.left()) > 0.0 { 1.0 } else { -1.0 };
                        p.yaw = c.vel.yaw();
                        // Thrown clear of the vehicle.
                        let push = c.vel * (0.35 + 0.1 * c.speed().min(6.0));
                        let f = cw.f();
                        p.o += push.dot(f.left());
                        p.a += push.dot(f);
                        hits.push(ci);
                        break;
                    }
                }
            }

            let mut target: Option<f32> = None;
            match p.state {
                State::Down => {
                    p.speed = 0.0;
                    if p.t > 6.0 {
                        p.state = State::Away;
                        p.t = 0.0;
                        p.a = clamp(p.a, -1.0, 1.0);
                    }
                }
                State::Wait => {
                    p.o = -p.dir * (edge + KERB);
                    p.speed = 0.0;
                    let lit = cw.group < 0 || walk_light(cw.group, light_t);
                    let shown = cw.group >= 0 || p.t > INTENT;
                    if lit && shown && self.clear_to_go(&p, cars) {
                        p.state = State::Cross;
                        p.t = 0.0;
                    }
                }
                State::Cross => {
                    target = Some(p.dir * (edge + KERB));
                    // Hold back from a vehicle standing on the crosswalk just ahead.
                    if self.blocked_ahead(&p, cars) {
                        target = None;
                        p.speed = 0.0;
                    }
                }
                State::Away => target = Some(p.dir * (edge + LINGER)),
                State::Linger => {
                    p.speed = 0.0;
                    if p.t > p.linger {
                        p.state = State::Back;
                        p.t = 0.0;
                        p.dir = -p.dir;
                    }
                }
                State::Back => target = Some(-p.dir * (edge + KERB)),
            }
            if let Some(goal) = target {
                let d = goal - p.o;
                let step = p.pace * dt;
                p.speed = p.pace;
                if d.abs() <= step {
                    p.o = goal;
                    p.t = 0.0;
                    p.state = match p.state {
                        State::Cross => State::Away,
                        State::Away => {
                            p.linger = 3.0 + 10.0 * hash(p.seed.wrapping_add((light_t * 10.0) as u32));
                            State::Linger
                        }
                        _ => State::Wait,
                    };
                } else {
                    p.o += d.signum() * step;
                }
                // Facing where they walk.
                let f = cw.f();
                p.yaw = (f.left() * d.signum()).yaw();
            } else if matches!(p.state, State::Wait) {
                let f = cw.f();
                p.yaw = (f.left() * p.dir).yaw();
            }
            p.phase += p.speed * dt * 4.2;
            self.list[k] = p;
        }
        hits
    }

    /// No vehicle is so close and fast that it could not stop short of the crosswalk, and none
    /// stands on it in the way.
    fn clear_to_go(&self, p: &Ped, cars: &[Car]) -> bool {
        let cw = &self.crossings[p.cw];
        let f = cw.f();
        for c in cars {
            let v = c.vel.dot(f);
            // Distance from the vehicle's nearest point to the crosswalk, along the traffic.
            let corners = c.body.corners();
            let mut near = f32::MAX;
            let mut across = (f32::MAX, f32::MIN);
            for q in corners {
                let (o, a) = cw.local(q);
                near = near.min(a.abs());
                across = (across.0.min(o), across.1.max(o));
            }
            let (_, ca) = cw.local(c.body.c);
            if across.1 < -cw.half - 1.0 || across.0 > cw.half + 1.0 {
                continue;
            }
            if self.covers(p.cw, &c.body, 0.4) {
                return false;
            }
            let gap = (near - CROSSWALK_HD).max(0.0);
            // Moving towards the crosswalk?
            let closing = if ca < 0.0 { v } else { -v };
            if closing > 0.8 && gap < closing * closing / (2.0 * FAIR_DECEL) + 3.0 {
                return false;
            }
        }
        true
    }

    fn blocked_ahead(&self, p: &Ped, cars: &[Car]) -> bool {
        let cw = &self.crossings[p.cw];
        let f = cw.f();
        let probe = cw.p + f.left() * (p.o + p.dir * 0.9) + f * p.a;
        cars.iter().any(|c| {
            let mut b = c.body;
            b.hu += 0.3;
            b.hw += 0.3;
            b.contains(probe)
        })
    }

    /// Whether a vehicle whose path crosses crosswalk `ci` between `lo` and `hi` (across it)
    /// must give way. `cautious` also counts anyone heading for the kerb or only just arrived
    /// there, which a careful driver (the demonstration) stops for before the rule demands it.
    pub fn must_yield(&self, ci: usize, lo: f32, hi: f32, cautious: bool) -> bool {
        let cw = &self.crossings[ci];
        let unsignalled = cw.group < 0;
        self.list.iter().filter(|p| p.cw == ci).any(|p| match p.state {
            // Not yet past the vehicle's side of the path.
            State::Cross => {
                if p.dir > 0.0 {
                    p.o < hi + 1.2
                } else {
                    p.o > lo - 1.2
                }
            }
            // Someone waiting to cross where there is no signal.
            State::Wait => unsignalled && (cautious || p.t > INTENT),
            State::Back => unsignalled && cautious && (p.o.abs() - cw.half - 0.2 - KERB) < 1.5,
            _ => false,
        })
    }

    /// Whether a vehicle body lies over crosswalk `ci` (with a margin), long ones included.
    fn covers(&self, ci: usize, body: &Obb, margin: f32) -> bool {
        let cw = &self.crossings[ci];
        if body.c.dist(cw.p) > cw.half + body.hu + body.hw + 4.0 {
            return false;
        }
        let u = body.ax;
        let w = body.ax.left();
        let nu = (body.hu / 0.8).ceil().max(1.0) as i32;
        for i in -nu..=nu {
            for j in -1..=1 {
                let q = body.c + u * (body.hu * i as f32 / nu as f32) + w * (body.hw * j as f32);
                let (o, a) = cw.local(q);
                if a.abs() < CROSSWALK_HD + margin && o.abs() < cw.half + margin {
                    return true;
                }
            }
        }
        false
    }

    /// The crosswalk a vehicle is over, if any, with its span across the crosswalk.
    pub fn over(&self, body: &Obb) -> Option<(usize, f32, f32)> {
        let corners = body.corners();
        for (i, cw) in self.crossings.iter().enumerate() {
            if self.covers(i, body, 0.3) {
                let mut lo = f32::MAX;
                let mut hi = f32::MIN;
                for q in corners {
                    let o = cw.local(q).0;
                    lo = lo.min(o);
                    hi = hi.max(o);
                }
                return Some((i, lo, hi));
            }
        }
        None
    }

    /// A moving vehicle over a crosswalk while it should be giving way.
    pub fn violation(&self, body: &Obb, speed: f32) -> bool {
        if speed < 0.4 {
            return false;
        }
        match self.over(body) {
            Some((i, lo, hi)) => self.must_yield(i, lo, hi, false),
            None => false,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::course::{Obstacle, NO_ID};

    fn car_at(p: V2, ax: V2, v: f32) -> Car {
        Car { body: Obb { c: p, ax, hu: 2.3, hw: 0.9, kind: Obstacle::Vehicle, inv_mass: 0.0, id: NO_ID }, vel: ax * v }
    }

    #[test]
    fn pedestrians_cross_and_drivers_must_yield() {
        let c = Course::build();
        assert!(c.crosswalks.len() >= 8);
        assert!(c.diamonds.len() >= 8, "diamonds: {}", c.diamonds.len());
        let mut peds = Peds::new(&c);
        // The unsignalled crossing on the loop.
        let ci = c.crosswalks.iter().position(|w| w.group < 0 && w.p.x == crate::course::LOOP_X).unwrap();
        let cw = c.crosswalks[ci];
        let mut crossed = false;
        let mut t = 0.0;
        while t < 60.0 {
            peds.step(1.0 / 30.0, t, &[]);
            if peds.list.iter().any(|p| p.cw == ci && p.state == State::Cross) {
                crossed = true;
                break;
            }
            t += 1.0 / 30.0;
        }
        assert!(crossed, "nobody crossed");
        // A car driving over the crosswalk now is in the wrong.
        let f = cw.f();
        let lane = cw.p + f.left() * (cw.half * 0.5);
        let car = car_at(lane, f, 8.0);
        assert!(peds.violation(&car.body, 8.0));
        // A car far away is not.
        let far = car_at(lane - f * 30.0, f, 8.0);
        assert!(!peds.violation(&far.body, 8.0));
        // Running someone down knocks them over.
        let k = peds.list.iter().position(|p| p.cw == ci && p.state == State::Cross).unwrap();
        let at = peds.pos(&peds.list[k]);
        let hits = peds.step(1.0 / 30.0, t, &[car_at(at, f, 6.0)]);
        assert_eq!(hits, vec![0]);
        assert_eq!(peds.list[k].state, State::Down);
    }

    #[test]
    fn nobody_steps_out_in_front_of_a_fast_car() {
        let c = Course::build();
        let mut peds = Peds::new(&c);
        let ci = c.crosswalks.iter().position(|w| w.group < 0).unwrap();
        let cw = c.crosswalks[ci];
        let f = cw.f();
        // Everyone on this crossing waits at the kerb with intent shown.
        for p in peds.list.iter_mut().filter(|p| p.cw == ci) {
            p.state = State::Wait;
            p.t = 5.0;
        }
        let car = car_at(cw.p + f.left() * (cw.half * 0.5) - f * 12.0, f, 11.0);
        peds.step(1.0 / 30.0, 0.0, &[car]);
        assert!(peds.list.iter().filter(|p| p.cw == ci).all(|p| p.state == State::Wait));
    }
}
