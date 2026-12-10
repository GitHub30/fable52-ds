//! Things beside the road that give way when a vehicle runs into them: course poles and
//! cones fall over and slide, sign posts, street lamps and signals bend, trees shake.
//!
//! A prop stands on its base point. Rooted props lean about that point on a spring, and a
//! post that is pushed too far keeps its bend. Loose props (a cone, a pole knocked off its
//! base) slide on the ground with friction and topple once they lean past their tipping angle.

use crate::course::Obstacle;
use crate::math::*;

const G: f32 = 9.81;
/// Height above the ground where a bumper meets a post.
const BUMPER_H: f32 = 0.5;

/// What a prop looks like; the game keeps one mesh per shared look and per unique sign.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Look {
    Pole,
    Cone,
    Lamp,
    /// Index into `Course::signs`.
    Sign(u16),
    /// Index into `Course::signals`.
    Signal(u16),
    /// Index into `Course::trees`.
    Tree(u16),
}

#[derive(Clone, Copy, Debug)]
pub struct Prop {
    pub look: Look,
    pub kind: Obstacle,
    pub home: V2,
    pub yaw0: f32,
    pub scale: f32,
    /// Collision radius while standing.
    pub r: f32,
    /// Mass the bumper feels; 0 for a tree, which does not give way.
    pub mass: f32,
    pub p: V2,
    pub v: V2,
    pub yaw: f32,
    pub spin: f32,
    /// Lean in radians, pointing the way the top has moved, and its rate.
    pub tilt: V2,
    pub tv: V2,
    /// Lean the spring pulls towards: a bent post stays bent.
    pub rest: V2,
    pub loose: bool,
    pub awake: bool,
}

impl Prop {
    pub fn new(look: Look, kind: Obstacle, p: V2, r: f32, yaw: f32, scale: f32) -> Prop {
        let mass = match (look, kind) {
            (Look::Cone, _) => 3.5,
            (Look::Pole, _) => 6.0,
            (Look::Tree(_), _) => 0.0,
            (Look::Lamp, _) => 320.0,
            (Look::Signal(_), _) => 700.0,
            (Look::Sign(_), _) if r > 0.07 => 260.0,
            _ => 90.0,
        };
        Prop {
            look,
            kind,
            home: p,
            yaw0: yaw,
            scale,
            r,
            mass,
            p,
            v: V2::default(),
            yaw,
            spin: 0.0,
            tilt: V2::default(),
            tv: V2::default(),
            rest: V2::default(),
            loose: look == Look::Cone,
            awake: false,
        }
    }

    pub fn reset(&mut self) {
        *self = Prop::new(self.look, self.kind, self.home, self.r, self.yaw0, self.scale);
    }

    fn rooted(&self) -> bool {
        !self.loose
    }

    /// Height of the centre of mass above the pivot, for toppling.
    fn cg(&self) -> f32 {
        match self.look {
            Look::Cone => 0.22,
            Look::Pole => 0.6,
            _ => 2.0,
        }
    }

    /// Lean beyond which a loose prop falls instead of righting itself.
    fn tip(&self) -> f32 {
        match self.look {
            Look::Cone => 0.62,
            _ => 0.12,
        }
    }

    /// Where a vehicle touches the prop now, and how big it is there; None when it lies flat
    /// enough to be driven over.
    pub fn shape(&self) -> Option<(V2, f32)> {
        let t = self.tilt.len();
        let dir = if t > 1e-5 { self.tilt * (1.0 / t) } else { V2::default() };
        if self.loose && t > 1.2 {
            // Lying flat: wheels roll over it.
            None
        } else if self.loose {
            // A falling pole: push it at its middle.
            let reach = match self.look {
                Look::Pole => 0.72,
                _ => 0.25,
            };
            let k = clamp(t / 1.2, 0.0, 1.0);
            let r = if self.look == Look::Pole { lerp(self.r, 0.12, k) } else { self.r };
            Some((self.p + dir * (t.sin() * reach), r))
        } else if t > 1.05 {
            None
        } else {
            Some((self.home + dir * (t.sin() * BUMPER_H), self.r))
        }
    }

    pub fn inv_mass(&self) -> f32 {
        if self.mass > 0.0 { 1.0 / self.mass } else { 0.0 }
    }

    /// A vehicle pushed it: `j` is the impulse on the prop, `shift` how far it was pushed out
    /// of the way, `at` the contact point.
    pub fn push(&mut self, j: V2, shift: V2, at: V2) {
        self.awake = true;
        if self.mass <= 0.0 {
            // Trees: the trunk holds, the crown shakes.
            let m = 2600.0 * self.scale * self.scale * self.scale;
            self.tv = self.tv + j * (BUMPER_H / (m * 9.0));
            return;
        }
        let dv = j * self.inv_mass();
        if self.loose {
            self.v = self.v + dv;
            self.p = self.p + shift;
            // Off-centre hits set it spinning, a hard one bowls it over.
            let off = (at - self.p).cross(dv);
            self.spin += clamp(off * 4.0, -12.0, 12.0);
            let speed = dv.len();
            if speed > 1.2 && self.tilt.len() < 0.3 {
                self.tv = self.tv + dv * (1.4 / self.cg().max(0.3));
            }
        } else {
            self.tv = self.tv + dv * (1.0 / BUMPER_H);
            self.tilt = self.tilt + shift * (1.0 / BUMPER_H);
            // A pole on a rubber foot comes off its base once it leans far enough.
            if self.look == Look::Pole && (self.tilt.len() > 0.4 || dv.len() > 2.5) {
                self.loose = true;
                self.v = dv * 0.6;
                self.tv = self.tv + dv * (1.0 / self.cg());
            }
        }
    }

    pub fn step(&mut self, dt: f32) {
        if !self.awake {
            return;
        }
        let t = self.tilt.len();
        let dir = if t > 1e-5 {
            self.tilt * (1.0 / t)
        } else if self.tv.len() > 1e-5 {
            self.tv.norm()
        } else {
            V2::from_yaw(self.yaw)
        };
        if self.rooted() {
            let (hz, zeta, give) = match self.look {
                Look::Tree(_) => (0.55, 0.09, 0.08),
                Look::Pole => (1.4, 0.15, 1.0),
                _ => (2.2, 0.06, 0.05),
            };
            let w = TAU * hz;
            let acc = (self.tilt - self.rest) * (-w * w) - self.tv * (2.0 * zeta * w);
            self.tv = self.tv + acc * dt;
            self.tilt = self.tilt + self.tv * dt;
            // Plastic bend: what goes past the give stays.
            let d = self.tilt - self.rest;
            let dl = d.len();
            if dl > give {
                self.rest = self.rest + d * ((dl - give) / dl);
            }
            let lim = if matches!(self.look, Look::Tree(_)) { 0.35 } else { 1.25 };
            let tl = self.tilt.len();
            if tl > lim {
                self.tilt = self.tilt * (lim / tl);
                self.rest = self.tilt;
                self.tv = V2::default();
            }
            let quiet = self.tv.len() < 0.004 && (self.tilt - self.rest).len() < 0.002;
            if quiet {
                self.tilt = self.rest;
                self.tv = V2::default();
                self.awake = false;
            }
            return;
        }
        // Loose: slide, spin and topple.
        let lying = t > 1.2;
        let mu = if lying { 0.6 } else { 0.45 };
        let sp = self.v.len();
        let dec = mu * G * dt;
        self.v = if sp > dec { self.v * ((sp - dec) / sp) } else { V2::default() };
        self.p = self.p + self.v * dt;
        self.spin *= 1.0 - clamp(dt * if lying { 5.0 } else { 3.0 }, 0.0, 1.0);
        self.yaw += self.spin * dt;
        // Gravity: past the tipping angle it falls the rest of the way, before it rights itself.
        let g_acc = if t > self.tip() { G / self.cg() * t.sin() } else { -G / self.cg() * (self.tip() - t) * 1.5 };
        let mut rate = self.tv.dot(dir) + g_acc * dt;
        rate *= 1.0 - clamp(dt * 1.5, 0.0, 1.0);
        let mut nt = t + rate * dt;
        let flat = core::f32::consts::FRAC_PI_2;
        if nt >= flat {
            // It lands on its side and stays there.
            nt = flat;
            rate = 0.0;
        }
        if nt <= 0.0 {
            nt = 0.0;
            rate = 0.0;
        }
        self.tilt = dir * nt;
        self.tv = dir * rate;
        if self.v.len() < 0.01 && self.spin.abs() < 0.02 && rate.abs() < 0.01 && (nt == 0.0 || nt == flat) {
            self.v = V2::default();
            self.spin = 0.0;
            self.awake = false;
        }
    }

    /// Placement for drawing: base point lifted so a lying body rests on its side.
    pub fn matrix(&self, y: f32) -> M4 {
        let t = self.tilt.len();
        let side = match self.look {
            Look::Cone => 0.19,
            Look::Pole => 0.04,
            _ => 0.0,
        };
        let base = if self.loose { self.p } else { self.home };
        let mut q = Quat::from_yaw(self.yaw);
        if t > 1e-4 {
            let d = self.tilt * (1.0 / t);
            q = Quat::axis_angle(v3(d.z, 0.0, -d.x), t).mul(q);
        }
        M4::from_rts(q, base.v3(y + side * t.sin()), v3(self.scale, self.scale, self.scale))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cone_topples_and_stops() {
        let mut c = Prop::new(Look::Cone, Obstacle::Cone, v2(0.0, 0.0), 0.16, 0.0, 1.0);
        c.push(v2(3.5 * 4.0, 0.0), v2(0.05, 0.0), v2(-0.1, 0.02));
        for _ in 0..600 {
            c.step(1.0 / 60.0);
        }
        assert!(!c.awake, "cone still moving");
        assert!(c.p.x > 0.3, "cone did not slide: {:?}", c.p);
        assert!(c.tilt.len() > 1.4, "cone did not fall: {}", c.tilt.len());
    }

    #[test]
    fn post_bends_and_settles() {
        let mut p = Prop::new(Look::Sign(0), Obstacle::Post, v2(0.0, 0.0), 0.05, 0.0, 1.0);
        p.push(v2(90.0 * 6.0, 0.0), v2(0.1, 0.0), v2(0.0, 0.0));
        for _ in 0..1200 {
            p.step(1.0 / 60.0);
        }
        assert!(!p.awake);
        assert!(p.tilt.x > 0.3, "post did not bend: {:?}", p.tilt);
    }

    #[test]
    fn tree_shakes_back() {
        let mut t = Prop::new(Look::Tree(0), Obstacle::Tree, v2(0.0, 0.0), 0.22, 0.0, 1.0);
        t.push(v2(7000.0, 0.0), V2::default(), v2(0.0, 0.0));
        let mut peak: f32 = 0.0;
        for _ in 0..1800 {
            t.step(1.0 / 60.0);
            peak = peak.max(t.tilt.len());
        }
        assert!(peak > 0.01 && peak < 0.2, "peak {}", peak);
        assert!(!t.awake && t.tilt.len() < 0.05);
    }
}
