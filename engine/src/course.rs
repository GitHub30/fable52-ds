//! Driving-school course layout: roads, kerbs, bays, obstacles and the ground
//! query used by the physics. All sizes are metres. X = east, Z = south.

use crate::math::*;
use crate::props::{Look, Prop};
use crate::town::{self, Town, GATE_HALF, GATE_Z};

pub const CURB_H: f32 = 0.12;
pub const CURB_W: f32 = 0.24;
pub const SIDEWALK_H: f32 = 0.14;

// Outer loop (centre line) and main roads.
pub const LOOP_X: f32 = 120.0;
pub const LOOP_Z: f32 = 60.0;
pub const LOOP_R: f32 = 22.0;
pub const HW_MAIN: f32 = 3.5;
pub const HW_SUB: f32 = 3.25;
pub const LANE_MAIN: f32 = 1.75;
pub const LANE_SUB: f32 = 1.625;

// Small (passenger car) S-curve and crank.
pub const S_X: f32 = -88.0;
pub const S_R: f32 = 7.5;
pub const S_ARC: f32 = 100.0;
pub const HW_S: f32 = 1.75;
pub const HW_CRANK: f32 = 2.0;
pub const CRANK_X: f32 = -44.0;
pub const CRANK_LEG: f32 = 15.0;
pub const CRANK_MID: f32 = 10.0;
pub const R2_Z: f32 = -30.0;

// Large-vehicle S-curve and crank.
pub const LS_X: f32 = 34.0;
pub const LS_R: f32 = 17.0;
pub const LS_ARC: f32 = 75.0;
pub const HW_LS: f32 = 3.1;
pub const LCRANK_X: f32 = 62.0;
pub const LCRANK_MID: f32 = 24.0;
pub const HW_LCRANK: f32 = 4.0;

// Hill road, level-crossing road, parking road.
pub const R3_X: f32 = -70.0;
pub const HILL_Z0: f32 = 12.0;
pub const HILL_RAMP: f32 = 13.0;
pub const HILL_TOP: f32 = 9.0;
pub const HILL_H: f32 = 1.25;
/// Front-bumper stop zone on the up-slope of the hill (z range).
pub const HILL_STOP: (f32, f32) = (17.0, 21.0);
pub const R4_X: f32 = -30.0;
pub const XING_Z: f32 = 30.0;
pub const R5_Z: f32 = 30.0;

/// Helicopter pad west of the school building: centre and half size.
pub const HELIPAD: V2 = V2 { x: -106.0, z: 87.0 };
pub const HELIPAD_HALF: f32 = 17.0;

pub const LOT_X0: f32 = -138.0;
pub const LOT_X1: f32 = 138.0;
pub const LOT_Z0: f32 = -78.0;
pub const LOT_Z1: f32 = 106.0;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u8)]
pub enum Surf {
    Grass = 0,
    Road = 1,
    Curb = 2,
    Sidewalk = 3,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Lines {
    None,
    /// Dashed centre line plus solid edge lines.
    TwoLane,
    /// Edge lines only.
    Edge,
}

#[derive(Clone, Copy, Debug)]
pub struct Seg {
    pub a: V2,
    pub b: V2,
    pub d: V2,
    pub len: f32,
    /// tan(half turn angle) at each end, used to mitre joints.
    pub ta: f32,
    pub tb: f32,
    /// Path distance at `a`.
    pub s0: f32,
}

#[derive(Clone, Debug)]
pub struct Road {
    pub pts: Vec<V2>,
    pub segs: Vec<Seg>,
    pub hw: f32,
    pub curb: bool,
    pub lines: Lines,
    pub hill: bool,
    pub min: V2,
    pub max: V2,
    pub closed: bool,
}

/// Oriented rectangle (asphalt apron, parking bay, pavement).
#[derive(Clone, Copy, Debug)]
pub struct Rect {
    pub c: V2,
    /// Unit vector of the local +u axis; local +w axis is `ax.left()`.
    pub ax: V2,
    pub hu: f32,
    pub hw: f32,
    pub surf: Surf,
    /// Kerb on edges: bit0 +u, bit1 -u, bit2 +w, bit3 -w.
    pub curb: u8,
}

/// Rounded junction corner: square [0,r]^2 on (d1,d2) minus the circle centred at (r,r).
#[derive(Clone, Copy, Debug)]
pub struct Fillet {
    pub corner: V2,
    pub d1: V2,
    pub d2: V2,
    pub r: f32,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Obstacle {
    Pole,
    Tree,
    Post,
    Cone,
    Building,
    Fence,
    Vehicle,
}

#[derive(Clone, Copy, Debug)]
pub struct Circle {
    pub p: V2,
    pub r: f32,
    pub kind: Obstacle,
}

#[derive(Clone, Copy, Debug)]
pub struct Obb {
    pub c: V2,
    pub ax: V2,
    pub hu: f32,
    pub hw: f32,
    pub kind: Obstacle,
    /// Inverse mass when it can be shoved (another vehicle), else 0.
    pub inv_mass: f32,
    /// Vehicle index for a vehicle's footprint, else `NO_ID`.
    pub id: u16,
}

pub const NO_ID: u16 = u16::MAX;

impl Obb {
    pub fn corners(&self) -> [V2; 4] {
        let u = self.ax * self.hu;
        let w = self.ax.left() * self.hw;
        [self.c + u + w, self.c + u - w, self.c - u - w, self.c - u + w]
    }
    pub fn contains(&self, p: V2) -> bool {
        let q = p - self.c;
        q.dot(self.ax).abs() <= self.hu && q.dot(self.ax.left()).abs() <= self.hw
    }
}

/// A zebra crossing across a road.
#[derive(Clone, Copy, Debug)]
pub struct Crosswalk {
    pub p: V2,
    /// Yaw of the traffic crossing it; the stripes run along it.
    pub yaw: f32,
    /// Half length across the road.
    pub half: f32,
    /// Signal group of the traffic, or -1 where there is no signal.
    pub group: i8,
}

/// Half depth of a crosswalk along the traffic, stripes included.
pub const CROSSWALK_HD: f32 = 1.5;

impl Crosswalk {
    pub fn f(&self) -> V2 {
        V2::from_yaw(self.yaw)
    }
    /// Position across the road (along `f().left()`) and along the traffic.
    pub fn local(&self, p: V2) -> (f32, f32) {
        let q = p - self.p;
        let f = self.f();
        (q.dot(f.left()), q.dot(f))
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Tree {
    pub p: V2,
    pub scale: f32,
    pub kind: u8,
}

/// Traffic signal head; `group` 0 = north-south approaches, 1 = east-west.
#[derive(Clone, Copy, Debug)]
pub struct Signal {
    /// Pole base.
    pub pole: V2,
    /// Lamp position.
    pub head: V2,
    /// Direction the lamps face.
    pub yaw: f32,
    pub group: u8,
}

#[derive(Clone, Copy, Debug)]
pub struct Sign {
    pub p: V2,
    pub yaw: f32,
    /// Atlas cell.
    pub cell: u8,
    /// 0 = round/triangular sign on a post, 1 = wide board, 2 = road paint.
    pub style: u8,
}

#[derive(Clone, Copy, Debug)]
pub struct StopLine {
    pub p: V2,
    pub yaw: f32,
    pub half: f32,
    /// 0 = stop sign, 1 = signal group 0, 2 = signal group 1, 3 = level crossing.
    pub kind: u8,
}

#[derive(Clone, Copy, Debug)]
pub struct Ground {
    pub h: f32,
    pub surf: Surf,
}

/// Turtle-graphics path builder: positive turns are to the left.
pub struct Turtle {
    pub p: V2,
    pub yaw: f32,
    pub pts: Vec<V2>,
    pub step: f32,
}

impl Turtle {
    pub fn new(p: V2, yaw: f32) -> Turtle {
        Turtle { p, yaw, pts: vec![p], step: 1.0 }
    }
    pub fn fwd(&mut self, d: f32) -> &mut Self {
        if d > 1e-4 {
            self.p = self.p + V2::from_yaw(self.yaw) * d;
            self.pts.push(self.p);
        }
        self
    }
    /// Arc of radius `r` turning by `deg` degrees (positive = left).
    pub fn arc(&mut self, r: f32, deg: f32) -> &mut Self {
        let ang = deg * DEG;
        let n = ((ang.abs() * r / self.step).ceil() as usize).max(2);
        let sgn = if ang >= 0.0 { 1.0 } else { -1.0 };
        let centre = self.p + V2::from_yaw(self.yaw).left() * (r * sgn);
        let y0 = self.yaw;
        for k in 1..=n {
            let y = y0 + ang * k as f32 / n as f32;
            // Position on the circle: centre minus the left vector at heading y.
            self.p = centre - V2::from_yaw(y).left() * (r * sgn);
            self.pts.push(self.p);
        }
        self.yaw = y0 + ang;
        self
    }
    /// Sharp corner (no arc).
    pub fn turn(&mut self, deg: f32) -> &mut Self {
        self.yaw += deg * DEG;
        self
    }
    /// Go forward until the given world z (or x) coordinate is reached along the heading.
    pub fn fwd_to_z(&mut self, z: f32) -> &mut Self {
        let f = V2::from_yaw(self.yaw);
        if f.z.abs() > 1e-4 {
            let d = (z - self.p.z) / f.z;
            self.fwd(d);
        }
        self
    }
    pub fn fwd_to_x(&mut self, x: f32) -> &mut Self {
        let f = V2::from_yaw(self.yaw);
        if f.x.abs() > 1e-4 {
            let d = (x - self.p.x) / f.x;
            self.fwd(d);
        }
        self
    }
}

/// Polyline through waypoints with each interior corner rounded by its radius.
/// When two neighbouring corners would overlap, both are shrunk proportionally.
pub fn rounded_path(wp: &[(f32, f32, f32)], step: f32) -> Vec<V2> {
    let n = wp.len();
    let pt = |i: usize| v2(wp[i].0, wp[i].1);
    // Tangent length wanted by each corner.
    let mut turn = vec![0.0f32; n];
    let mut tan = vec![0.0f32; n];
    for i in 1..n.saturating_sub(1) {
        if wp[i].2 <= 0.0 {
            continue;
        }
        let d0 = (pt(i) - pt(i - 1)).norm();
        let d1 = (pt(i + 1) - pt(i)).norm();
        turn[i] = wrap_angle(d1.yaw() - d0.yaw());
        if turn[i].abs() > 1e-3 {
            tan[i] = wp[i].2 * (turn[i].abs() * 0.5).tan();
        }
    }
    for i in 0..n.saturating_sub(1) {
        let d = pt(i).dist(pt(i + 1));
        let need = tan[i] + tan[i + 1];
        if need > d && need > 0.0 {
            let k = d / need;
            tan[i] *= k;
            tan[i + 1] *= k;
        }
    }
    // A corner shrunk by its second neighbour may now leave slack on the first; that is fine.
    let mut out: Vec<V2> = Vec::new();
    let push = |out: &mut Vec<V2>, p: V2| {
        if out.last().map_or(true, |l| l.dist(p) > 1e-3) {
            out.push(p);
        }
    };
    for i in 0..n {
        let p = pt(i);
        if i == 0 || i == n - 1 || tan[i] <= 0.0 {
            push(&mut out, p);
            continue;
        }
        let d0 = (p - pt(i - 1)).norm();
        let t = tan[i];
        let r = t / (turn[i].abs() * 0.5).tan();
        let start = p - d0 * t;
        let sgn = if turn[i] > 0.0 { 1.0 } else { -1.0 };
        let centre = start + d0.left() * (r * sgn);
        let y0 = d0.yaw();
        let k = ((turn[i].abs() * r / step).ceil() as usize).max(3);
        for j in 0..=k {
            let y = y0 + turn[i] * j as f32 / k as f32;
            push(&mut out, centre - V2::from_yaw(y).left() * (r * sgn));
        }
    }
    out
}

impl Road {
    pub fn new(pts: Vec<V2>, hw: f32, curb: bool, lines: Lines, closed: bool) -> Road {
        let mut pts = pts;
        // Drop duplicate points.
        pts.dedup_by(|a, b| a.dist(*b) < 1e-4);
        if closed && pts.len() > 2 && pts[0].dist(*pts.last().unwrap()) < 1e-3 {
            pts.pop();
        }
        let n = pts.len();
        let seg_count = if closed { n } else { n - 1 };
        let mut segs = Vec::with_capacity(seg_count);
        let mut s = 0.0;
        for i in 0..seg_count {
            let a = pts[i];
            let b = pts[(i + 1) % n];
            let len = a.dist(b);
            segs.push(Seg { a, b, d: (b - a).norm(), len, ta: 0.0, tb: 0.0, s0: s });
            s += len;
        }
        for i in 0..seg_count {
            let prev = if i > 0 {
                Some(i - 1)
            } else if closed {
                Some(seg_count - 1)
            } else {
                None
            };
            if let Some(p) = prev {
                let turn = wrap_angle(segs[i].d.yaw() - segs[p].d.yaw());
                let t = (turn.abs() * 0.5).tan();
                segs[i].ta = t;
                segs[p].tb = t;
            }
        }
        let m = hw + CURB_W + 0.5;
        let mut min = v2(f32::MAX, f32::MAX);
        let mut max = v2(f32::MIN, f32::MIN);
        for p in &pts {
            min = v2(min.x.min(p.x - m), min.z.min(p.z - m));
            max = v2(max.x.max(p.x + m), max.z.max(p.z + m));
        }
        Road { pts, segs, hw, curb, lines, hill: false, min, max, closed }
    }

    pub fn length(&self) -> f32 {
        self.segs.last().map_or(0.0, |s| s.s0 + s.len)
    }

    /// 0 = outside, 1 = on the road, 2 = within the kerb band (when the road has kerbs).
    /// `edge` receives the distance beyond the road edge for kerb hits.
    #[inline]
    pub fn classify(&self, p: V2, edge: &mut f32) -> u8 {
        if p.x < self.min.x || p.x > self.max.x || p.z < self.min.z || p.z > self.max.z {
            return 0;
        }
        let lim = if self.curb { self.hw + CURB_W } else { self.hw };
        let mut res = 0u8;
        for sg in &self.segs {
            let rel = p - sg.a;
            let lat = rel.dot(sg.d.left()).abs();
            if lat > lim {
                continue;
            }
            let t = rel.dot(sg.d);
            if t < -sg.ta * lat - 1e-4 || t > sg.len + sg.tb * lat + 1e-4 {
                continue;
            }
            if lat <= self.hw {
                return 1;
            }
            res = 2;
            if lat - self.hw < *edge {
                *edge = lat - self.hw;
            }
        }
        res
    }

    /// Offset polyline (positive = left of travel) with mitred joints.
    pub fn offset(&self, off: f32) -> Vec<V2> {
        let n = self.pts.len();
        let mut out = Vec::with_capacity(n + 1);
        for i in 0..n {
            let (dp, dn) = if self.closed {
                (self.segs[(i + n - 1) % n].d, self.segs[i].d)
            } else if i == 0 {
                (self.segs[0].d, self.segs[0].d)
            } else if i == n - 1 {
                (self.segs[n - 2].d, self.segs[n - 2].d)
            } else {
                (self.segs[i - 1].d, self.segs[i].d)
            };
            let bis = (dp.left() + dn.left()).norm();
            let c = bis.dot(dn.left()).max(0.3);
            out.push(self.pts[i] + bis * (off / c));
        }
        if self.closed {
            out.push(out[0]);
        }
        out
    }

    /// Point and direction at path distance `s`.
    pub fn at(&self, s: f32) -> (V2, V2) {
        for sg in &self.segs {
            if s <= sg.s0 + sg.len {
                return (sg.a + sg.d * (s - sg.s0).max(0.0), sg.d);
            }
        }
        let l = self.segs.last().unwrap();
        (l.b, l.d)
    }
}

impl Rect {
    #[inline]
    pub fn local(&self, p: V2) -> (f32, f32) {
        let q = p - self.c;
        (q.dot(self.ax), q.dot(self.ax.left()))
    }
    #[inline]
    pub fn contains(&self, p: V2) -> bool {
        let (u, w) = self.local(p);
        u.abs() <= self.hu && w.abs() <= self.hw
    }
    /// Distance beyond a kerbed edge, if `p` is inside that edge's kerb band.
    pub fn curb_band(&self, p: V2) -> Option<f32> {
        if self.curb == 0 {
            return None;
        }
        let (u, w) = self.local(p);
        let (au, aw) = (u.abs(), w.abs());
        if au > self.hu + CURB_W || aw > self.hw + CURB_W {
            return None;
        }
        let mut best: Option<f32> = None;
        let mut take = |d: f32| {
            if d > 0.0 && d <= CURB_W && best.map_or(true, |b| d < b) {
                best = Some(d);
            }
        };
        if self.curb & 1 != 0 && aw <= self.hw + CURB_W {
            take(u - self.hu);
        }
        if self.curb & 2 != 0 && aw <= self.hw + CURB_W {
            take(-u - self.hu);
        }
        if self.curb & 4 != 0 && au <= self.hu + CURB_W {
            take(w - self.hw);
        }
        if self.curb & 8 != 0 && au <= self.hu + CURB_W {
            take(-w - self.hw);
        }
        best
    }
    pub fn corners(&self) -> [V2; 4] {
        let u = self.ax * self.hu;
        let w = self.ax.left() * self.hw;
        [self.c + u + w, self.c + u - w, self.c - u - w, self.c - u + w]
    }
}

impl Fillet {
    #[inline]
    pub fn contains(&self, p: V2) -> bool {
        let q = p - self.corner;
        let a = q.dot(self.d1);
        let b = q.dot(self.d2);
        if a < 0.0 || b < 0.0 || a > self.r || b > self.r {
            return false;
        }
        let (da, db) = (a - self.r, b - self.r);
        da * da + db * db >= self.r * self.r
    }
}

/// Smooth ramp 0..1 with parabolic ends and a constant-gradient middle.
fn ramp(t: f32) -> f32 {
    let r = 0.16;
    let t = clamp(t, 0.0, 1.0);
    if t < r {
        t * t / (2.0 * r * (1.0 - r))
    } else if t < 1.0 - r {
        (t - r * 0.5) / (1.0 - r)
    } else {
        1.0 - (1.0 - t) * (1.0 - t) / (2.0 * r * (1.0 - r))
    }
}

/// Height of the hill road surface at distance `z` along the hill road.
pub fn hill_profile(z: f32) -> f32 {
    let a = HILL_Z0;
    let b = a + HILL_RAMP;
    let c = b + HILL_TOP;
    let d = c + HILL_RAMP;
    if z <= a || z >= d {
        0.0
    } else if z < b {
        HILL_H * ramp((z - a) / HILL_RAMP)
    } else if z <= c {
        HILL_H
    } else {
        HILL_H * ramp((d - z) / HILL_RAMP)
    }
}

/// Ground height contributed by the hill and its embankment.
pub fn hill_height(p: V2) -> f32 {
    if p.z < HILL_Z0 - 1.0 || p.z > HILL_Z0 + 2.0 * HILL_RAMP + HILL_TOP + 1.0 {
        return 0.0;
    }
    let lat = (p.x - R3_X).abs();
    if lat > HW_SUB + 6.0 {
        return 0.0;
    }
    let h = hill_profile(p.z);
    let over = lat - (HW_SUB + 0.6);
    if over <= 0.0 {
        h
    } else {
        (h - over / 1.6).max(0.0)
    }
}

pub struct Course {
    pub roads: Vec<Road>,
    pub rects: Vec<Rect>,
    pub fillets: Vec<Fillet>,
    pub circles: Vec<Circle>,
    pub obbs: Vec<Obb>,
    /// Obstacles that give way when hit; `circles` keeps only the fixed ones.
    pub props: Vec<Prop>,
    pub town: Town,
    pub trees: Vec<Tree>,
    pub poles: Vec<V2>,
    pub cones: Vec<V2>,
    pub signals: Vec<Signal>,
    pub signs: Vec<Sign>,
    pub stop_lines: Vec<StopLine>,
    pub crosswalks: Vec<Crosswalk>,
    /// "Crosswalk ahead" diamonds painted on the approach lanes: centre and travel yaw.
    pub diamonds: Vec<(V2, f32)>,
    /// Level-crossing warning posts (position, facing yaw).
    pub xing_posts: Vec<(V2, f32)>,
    /// Street lamps (position, facing yaw).
    pub lamps: Vec<(V2, f32)>,
    /// Buildings: centre, half sizes, height, style.
    pub buildings: Vec<(V2, V2, f32, u8)>,
    pub idx_s: usize,
    pub idx_crank: usize,
    pub idx_ls: usize,
    pub idx_lcrank: usize,
    pub idx_hill: usize,
    /// Centre-line end points of the S and crank courses (exit onto the loop).
    pub s_exit: V2,
    pub ls_exit: V2,
    pub crank_exit: V2,
    pub lcrank_exit: V2,
}

/// Parking / turning bays (centre, half size along x, half size along z).
pub const BAY_TURN: (f32, f32, f32, f32) = (32.5, 22.75, 2.5, 4.0);
pub const BAY_PARALLEL: (f32, f32, f32, f32) = (54.0, 25.25, 4.0, 1.5);
pub const BAY_LARGE: (f32, f32, f32, f32) = (84.0, 40.75, 4.0, 7.5);

impl Course {
    pub fn build() -> Course {
        let mut c = Course {
            roads: Vec::new(),
            rects: Vec::new(),
            fillets: Vec::new(),
            circles: Vec::new(),
            obbs: Vec::new(),
            props: Vec::new(),
            town: Town::default(),
            trees: Vec::new(),
            poles: Vec::new(),
            cones: Vec::new(),
            signals: Vec::new(),
            signs: Vec::new(),
            stop_lines: Vec::new(),
            crosswalks: Vec::new(),
            diamonds: Vec::new(),
            xing_posts: Vec::new(),
            lamps: Vec::new(),
            buildings: Vec::new(),
            idx_s: 0,
            idx_crank: 0,
            idx_ls: 0,
            idx_lcrank: 0,
            idx_hill: 0,
            s_exit: v2(0.0, 0.0),
            ls_exit: v2(0.0, 0.0),
            crank_exit: v2(0.0, 0.0),
            lcrank_exit: v2(0.0, 0.0),
        };
        let north = 0.0;
        let east = -90.0 * DEG;
        let south = 180.0 * DEG;

        // --- Outer loop (closed, drawn clockwise starting on the south straight heading west).
        let mut t = Turtle::new(v2(0.0, LOOP_Z), 90.0 * DEG);
        t.fwd(LOOP_X - LOOP_R).arc(LOOP_R, -90.0);
        t.fwd(2.0 * (LOOP_Z - LOOP_R)).arc(LOOP_R, -90.0);
        t.fwd(2.0 * (LOOP_X - LOOP_R)).arc(LOOP_R, -90.0);
        t.fwd(2.0 * (LOOP_Z - LOOP_R)).arc(LOOP_R, -90.0);
        t.fwd(LOOP_X - LOOP_R);
        c.roads.push(Road::new(t.pts, HW_MAIN, false, Lines::TwoLane, true));

        // --- Main roads.
        c.roads.push(Road::new(vec![v2(0.0, LOOP_Z), v2(0.0, -LOOP_Z)], HW_MAIN, false, Lines::TwoLane, false));
        c.roads.push(Road::new(vec![v2(-LOOP_X, 0.0), v2(LOOP_X, 0.0)], HW_MAIN, false, Lines::TwoLane, false));
        // --- Secondary roads.
        c.roads.push(Road::new(vec![v2(-LOOP_X, R2_Z), v2(0.0, R2_Z)], HW_SUB, false, Lines::TwoLane, false));
        // Hill road (finely sampled so the surface follows the profile).
        let mut hp = Vec::new();
        let mut z = 0.0;
        while z < LOOP_Z + 1e-3 {
            hp.push(v2(R3_X, z));
            z += 0.5;
        }
        let mut hill = Road::new(hp, HW_SUB, false, Lines::TwoLane, false);
        hill.hill = true;
        c.idx_hill = c.roads.len();
        c.roads.push(hill);
        c.roads.push(Road::new(vec![v2(R4_X, 0.0), v2(R4_X, LOOP_Z)], HW_SUB, false, Lines::TwoLane, false));
        c.roads.push(Road::new(vec![v2(0.0, R5_Z), v2(LOOP_X, R5_Z)], HW_SUB, false, Lines::TwoLane, false));

        // --- Small S-curve: R2 -> north straight of the loop.
        let mut t = Turtle::new(v2(S_X, R2_Z), north);
        t.step = 0.6;
        let arcs_north = 2.0 * S_R * (S_ARC * DEG).sin();
        let lead = (LOOP_Z + R2_Z - arcs_north) * 0.5;
        t.fwd(lead).arc(S_R, -S_ARC).arc(S_R, S_ARC).fwd_to_z(-LOOP_Z);
        c.s_exit = t.p;
        c.idx_s = c.roads.len();
        c.roads.push(Road::new(t.pts, HW_S, true, Lines::None, false));

        // --- Small crank.
        let mut t = Turtle::new(v2(CRANK_X, R2_Z), north);
        t.fwd(CRANK_LEG).turn(-90.0).fwd(CRANK_MID).turn(90.0).fwd_to_z(-LOOP_Z);
        c.crank_exit = t.p;
        c.idx_crank = c.roads.len();
        c.roads.push(Road::new(t.pts, HW_CRANK, true, Lines::None, false));

        // --- Large S-curve: main east-west road -> north straight.
        let mut t = Turtle::new(v2(LS_X, 0.0), north);
        t.step = 1.0;
        let arcs_north = 2.0 * LS_R * (LS_ARC * DEG).sin();
        let lead = (LOOP_Z - arcs_north) * 0.5;
        t.fwd(lead).arc(LS_R, -LS_ARC).arc(LS_R, LS_ARC).fwd_to_z(-LOOP_Z);
        c.ls_exit = t.p;
        c.idx_ls = c.roads.len();
        c.roads.push(Road::new(t.pts, HW_LS, true, Lines::None, false));

        // --- Large crank.
        let mut t = Turtle::new(v2(LCRANK_X, 0.0), north);
        t.fwd(LOOP_Z * 0.5).turn(-90.0).fwd(LCRANK_MID).turn(90.0).fwd_to_z(-LOOP_Z);
        c.lcrank_exit = t.p;
        c.idx_lcrank = c.roads.len();
        c.roads.push(Road::new(t.pts, HW_LCRANK, true, Lines::None, false));

        // --- Asphalt patches: school apron and practice bays.
        let rect = |cx: f32, cz: f32, hx: f32, hz: f32, surf: Surf, curb: u8| Rect {
            c: v2(cx, cz),
            ax: v2(1.0, 0.0),
            hu: hx,
            hw: hz,
            surf,
            curb,
        };
        // local +u = east, +w = left of east = north (-z).
        c.rects.push(rect(0.0, 73.0, 44.0, 9.5, Surf::Road, 0));
        c.rects.push(rect(0.0, 84.5, 44.0, 2.0, Surf::Sidewalk, 0));
        c.rects.push(rect(HELIPAD.x, HELIPAD.z, HELIPAD_HALF, HELIPAD_HALF, Surf::Road, 0));
        // Turn-around bay (north side of R5): kerbs on east, west and north edges.
        c.rects.push(rect(BAY_TURN.0, BAY_TURN.1, BAY_TURN.2, BAY_TURN.3, Surf::Road, 1 | 2 | 4));
        c.rects.push(rect(BAY_PARALLEL.0, BAY_PARALLEL.1, BAY_PARALLEL.2, BAY_PARALLEL.3, Surf::Road, 1 | 2 | 4));
        // Large bay (south side of R5): kerbs on east, west and south edges.
        c.rects.push(rect(BAY_LARGE.0, BAY_LARGE.1, BAY_LARGE.2, BAY_LARGE.3, Surf::Road, 1 | 2 | 8));

        // --- Junction fillets.
        // Loop straights with the main roads (T junctions from inside).
        c.junction(v2(0.0, LOOP_Z), east, HW_MAIN, HW_MAIN, [true, true, true, false], 5.0);
        c.junction(v2(0.0, -LOOP_Z), east, HW_MAIN, HW_MAIN, [true, true, false, true], 5.0);
        c.junction(v2(-LOOP_X, 0.0), north, HW_MAIN, HW_MAIN, [true, true, false, true], 5.0);
        c.junction(v2(LOOP_X, 0.0), north, HW_MAIN, HW_MAIN, [true, true, true, true], 5.0);
        // Centre crossroads.
        c.junction(v2(0.0, 0.0), north, HW_MAIN, HW_MAIN, [true, true, true, true], 5.0);
        // R2 ends.
        c.junction(v2(-LOOP_X, R2_Z), north, HW_MAIN, HW_SUB, [true, true, false, true], 5.0);
        c.junction(v2(0.0, R2_Z), north, HW_MAIN, HW_SUB, [true, true, true, false], 5.0);
        // R3 / R4 ends (north end on the main E-W road, south end on the loop).
        for x in [R3_X, R4_X] {
            c.junction(v2(x, 0.0), east, HW_MAIN, HW_SUB, [true, true, false, true], 5.0);
            c.junction(v2(x, LOOP_Z), east, HW_MAIN, HW_SUB, [true, true, true, false], 5.0);
        }
        // R5 ends.
        c.junction(v2(0.0, R5_Z), north, HW_MAIN, HW_SUB, [true, true, false, true], 5.0);
        c.junction(v2(LOOP_X, R5_Z), north, HW_MAIN, HW_SUB, [true, true, true, false], 5.0);
        // S / crank entries on R2 and exits on the loop.
        c.junction(v2(S_X, R2_Z), east, HW_SUB, HW_S, [true, true, true, false], 3.0);
        c.junction(v2(CRANK_X, R2_Z), east, HW_SUB, HW_CRANK, [true, true, true, false], 3.0);
        let (sx, cx) = (c.s_exit.x, c.crank_exit.x);
        c.junction(v2(sx, -LOOP_Z), east, HW_MAIN, HW_S, [true, true, false, true], 3.0);
        c.junction(v2(cx, -LOOP_Z), east, HW_MAIN, HW_CRANK, [true, true, false, true], 3.0);
        // Large S / crank.
        c.junction(v2(LS_X, 0.0), east, HW_MAIN, HW_LS, [true, true, true, false], 9.0);
        c.junction(v2(LCRANK_X, 0.0), east, HW_MAIN, HW_LCRANK, [true, true, true, false], 8.0);
        let (lsx, lcx) = (c.ls_exit.x, c.lcrank_exit.x);
        c.junction(v2(lsx, -LOOP_Z), east, HW_MAIN, HW_LS, [true, true, false, true], 9.0);
        c.junction(v2(lcx, -LOOP_Z), east, HW_MAIN, HW_LCRANK, [true, true, false, true], 8.0);
        // Apron entrances (two openings onto the south straight are simply the shared edge).

        town::roads(&mut c);
        c.place_features(south);
        town::features(&mut c);
        c.paint_diamonds();
        c
    }

    /// Add fillets for a junction at `p`. Road A runs along `yaw_a` with half width `hw_a`;
    /// road B is perpendicular with half width `hw_b`. `arms` = [A forward, A back, B left, B right].
    pub(crate) fn junction(&mut self, p: V2, yaw_a: f32, hw_a: f32, hw_b: f32, arms: [bool; 4], r: f32) {
        let fa = V2::from_yaw(yaw_a);
        let fb = fa.left();
        for (ia, sa) in [(0usize, 1.0f32), (1, -1.0)] {
            for (ib, sb) in [(2usize, 1.0f32), (3, -1.0)] {
                if arms[ia] && arms[ib] {
                    let corner = p + fa * (sa * hw_b) + fb * (sb * hw_a);
                    self.fillets.push(Fillet { corner, d1: fa * sa, d2: fb * sb, r });
                }
            }
        }
    }

    fn place_features(&mut self, _south: f32) {
        // --- Poles along the S-curve and crank kerbs.
        for (idx, spacing, back) in [
            (self.idx_s, 3.2f32, 0.34f32),
            (self.idx_crank, 2.6, 0.34),
            (self.idx_ls, 5.0, 0.5),
            (self.idx_lcrank, 4.5, 0.5),
        ] {
            let road = self.roads[idx].clone();
            let total = road.length();
            for side in [-1.0f32, 1.0] {
                let mut s = 5.0;
                while s < total - 5.0 {
                    let (p, d) = road.at(s);
                    let q = p + d.left() * (side * (road.hw + back));
                    // Skip poles that would stand on tarmac (mitred corners, fillets).
                    if !self.on_tarmac(q) && !self.near_tarmac(q, back * 0.8) {
                        self.poles.push(q);
                    }
                    s += spacing;
                }
            }
            // Corner poles for the cranks: outer and inner corners.
            if idx == self.idx_crank || idx == self.idx_lcrank {
                let n = road.pts.len();
                for i in 1..n - 1 {
                    let d0 = road.segs[i - 1].d;
                    let d1 = road.segs[i].d;
                    let turn = wrap_angle(d1.yaw() - d0.yaw());
                    let sgn = if turn > 0.0 { 1.0 } else { -1.0 };
                    let k = road.hw + back;
                    // Outer corner is away from the turn direction.
                    let outer = road.pts[i] + d0 * k - d0.left() * (sgn * k);
                    let inner = road.pts[i] - d0 * k + d0.left() * (sgn * k);
                    self.poles.push(outer);
                    self.poles.push(inner);
                }
            }
        }
        // Remove near-duplicate poles.
        let mut uniq: Vec<V2> = Vec::new();
        for p in self.poles.drain(..) {
            if uniq.iter().all(|q| q.dist(p) > 1.0) {
                uniq.push(p);
            }
        }
        self.poles = uniq;
        for p in self.poles.clone() {
            self.add_prop(Look::Pole, Obstacle::Pole, p, 0.045, 0.0, 1.0);
        }

        // --- Poles at the bay corners.
        for (bx, bz, hx, hz) in [BAY_TURN, BAY_PARALLEL, BAY_LARGE] {
            let k = CURB_W + 0.15;
            for (sx, sz) in [(-1.0f32, -1.0f32), (1.0, -1.0), (-1.0, 1.0), (1.0, 1.0)] {
                let p = v2(bx + sx * (hx + k), bz + sz * (hz + k));
                if !self.on_tarmac(p) {
                    self.poles.push(p);
                    self.add_prop(Look::Pole, Obstacle::Pole, p, 0.045, 0.0, 1.0);
                }
            }
        }

        // --- Traffic signals at the centre crossroads. Each head faces its approach
        // from the far-left corner (left-hand traffic).
        let far = HW_MAIN + 1.4;
        // Approach heading north (from the south): head on the far (north) side, facing south.
        self.signals.push(Signal { pole: v2(-far, -far), head: v2(-LANE_MAIN, -far), yaw: 180.0 * DEG, group: 0 });
        // Approach heading south: far (south) side, facing north.
        self.signals.push(Signal { pole: v2(far, far), head: v2(LANE_MAIN, far), yaw: 0.0, group: 0 });
        // Approach heading east: far (east) side, facing west.
        self.signals.push(Signal { pole: v2(far, -far), head: v2(far, -LANE_MAIN), yaw: 90.0 * DEG, group: 1 });
        // Approach heading west: far (west) side, facing east.
        self.signals.push(Signal { pole: v2(-far, far), head: v2(-far, LANE_MAIN), yaw: -90.0 * DEG, group: 1 });
        for (k, s) in self.signals.clone().iter().enumerate() {
            self.add_prop(Look::Signal(k as u16), Obstacle::Post, s.pole, 0.11, 0.0, 1.0);
        }
        // Stop lines and crosswalks on the four approaches (lane on the left of travel).
        for k in 0..4 {
            let yaw = k as f32 * 90.0 * DEG;
            let f = V2::from_yaw(yaw);
            let centre = f * -9.0;
            self.stop_lines.push(StopLine { p: centre + f.left() * LANE_MAIN, yaw, half: LANE_MAIN - 0.15, kind: 1 + (k % 2) as u8 });
            self.crosswalks.push(Crosswalk { p: f * -6.2, yaw, half: HW_MAIN - 0.2, group: (k % 2) as i8 });
        }
        // A crossing without signals on the loop's east straight.
        self.crosswalks.push(Crosswalk { p: v2(LOOP_X, -20.0), yaw: 0.0, half: HW_MAIN - 0.2, group: -1 });

        // --- Stop lines + stop signs where side roads meet bigger roads.
        let mut stops: Vec<(V2, f32, f32)> = Vec::new();
        // Exits of S and crank courses onto the north straight (heading north).
        stops.push((v2(self.s_exit.x, -LOOP_Z + HW_MAIN + 1.2), 0.0, HW_S - 0.2));
        stops.push((v2(self.crank_exit.x, -LOOP_Z + HW_MAIN + 1.2), 0.0, HW_CRANK - 0.2));
        stops.push((v2(self.ls_exit.x, -LOOP_Z + HW_MAIN + 1.4), 0.0, HW_LS - 0.2));
        stops.push((v2(self.lcrank_exit.x, -LOOP_Z + HW_MAIN + 1.4), 0.0, HW_LCRANK - 0.2));
        // R3 and R4 south ends (heading south, left lane = east side).
        for x in [R3_X, R4_X] {
            stops.push((v2(x + LANE_SUB, LOOP_Z - HW_MAIN - 1.2), 180.0 * DEG, LANE_SUB - 0.15));
            // North ends (heading north, left lane = west side).
            stops.push((v2(x - LANE_SUB, HW_MAIN + 1.2), 0.0, LANE_SUB - 0.15));
        }
        // R2 east end (heading east, left lane = north side) and west end.
        stops.push((v2(-HW_MAIN - 1.2, R2_Z - LANE_SUB), -90.0 * DEG, LANE_SUB - 0.15));
        stops.push((v2(-LOOP_X + HW_MAIN + 1.2, R2_Z + LANE_SUB), 90.0 * DEG, LANE_SUB - 0.15));
        // R5 ends.
        stops.push((v2(HW_MAIN + 1.2, R5_Z + LANE_SUB), 90.0 * DEG, LANE_SUB - 0.15));
        stops.push((v2(LOOP_X - HW_MAIN - 1.2, R5_Z - LANE_SUB), -90.0 * DEG, LANE_SUB - 0.15));
        for (p, yaw, half) in stops {
            self.stop_lines.push(StopLine { p, yaw, half, kind: 0 });
            let f = V2::from_yaw(yaw);
            // Sign on the left verge, facing oncoming drivers (opposite to travel).
            let sp = p + f.left() * (half + 1.3) + f * 0.6;
            if !self.on_tarmac(sp) {
                self.signs.push(Sign { p: sp, yaw: yaw + PI, cell: 0, style: 0 });
                self.add_prop(Look::Sign(self.signs.len() as u16 - 1), Obstacle::Post, sp, 0.05, 0.0, 1.0);
            }
            // "Stop" road paint just before the line.
            self.signs.push(Sign { p: p - f * 3.2, yaw, cell: 1, style: 2 });
        }

        // --- Level crossing on R4: stop lines both ways, warning posts.
        for (yaw, lane) in [(180.0 * DEG, LANE_SUB), (0.0, -LANE_SUB)] {
            let f = V2::from_yaw(yaw);
            let centre = v2(R4_X, XING_Z);
            let p = centre - f * 3.4 + v2(lane, 0.0);
            self.stop_lines.push(StopLine { p, yaw, half: LANE_SUB - 0.15, kind: 3 });
            let post = centre - f * 2.6 + f.left() * (HW_SUB + 0.9);
            self.xing_posts.push((post, yaw + PI));
            self.circles.push(Circle { p: post, r: 0.07, kind: Obstacle::Post });
            // Warning sign further back.
            let sp = centre - f * 16.0 + f.left() * (HW_SUB + 1.2);
            self.signs.push(Sign { p: sp, yaw: yaw + PI, cell: 4, style: 0 });
            self.add_prop(Look::Sign(self.signs.len() as u16 - 1), Obstacle::Post, sp, 0.05, 0.0, 1.0);
        }

        // --- Course name boards.
        let board = |s: &mut Course, x: f32, z: f32, yaw: f32, cell: u8| {
            s.signs.push(Sign { p: v2(x, z), yaw, cell, style: 1 });
            s.add_prop(Look::Sign(s.signs.len() as u16 - 1), Obstacle::Post, v2(x, z), 0.08, 0.0, 1.0);
        };
        // Facing drivers travelling east on R2 (boards face west).
        board(self, S_X - HW_S - 2.6, R2_Z - HW_SUB - 2.0, 90.0 * DEG, 8);
        board(self, CRANK_X - HW_CRANK - 2.6, R2_Z - HW_SUB - 2.0, 90.0 * DEG, 9);
        board(self, LS_X - HW_LS - 10.5, -HW_MAIN - 2.4, 90.0 * DEG, 8);
        board(self, LCRANK_X - HW_LCRANK - 10.5, -HW_MAIN - 2.4, 90.0 * DEG, 9);
        // Hill and crossing boards face north (drivers heading south).
        board(self, R3_X + HW_SUB + 2.4, 7.5, 0.0, 10);
        board(self, R4_X + HW_SUB + 2.4, 7.5, 0.0, 11);
        // Bays (face west).
        board(self, BAY_TURN.0 - BAY_TURN.2 - 3.0, R5_Z - HW_SUB - 2.0, 90.0 * DEG, 12);
        board(self, BAY_PARALLEL.0 - BAY_PARALLEL.2 - 3.0, R5_Z - HW_SUB - 2.0, 90.0 * DEG, 13);
        // Speed limit signs on the loop.
        self.signs.push(Sign { p: v2(70.0, LOOP_Z + HW_MAIN + 1.2), yaw: -90.0 * DEG, cell: 2, style: 0 });
        self.signs.push(Sign { p: v2(-70.0, -LOOP_Z - HW_MAIN - 1.2), yaw: 90.0 * DEG, cell: 2, style: 0 });
        self.signs.push(Sign { p: v2(-LOOP_X - HW_MAIN - 1.2, 30.0), yaw: 180.0 * DEG, cell: 3, style: 0 });
        self.signs.push(Sign { p: v2(LOOP_X + HW_MAIN + 1.2, -30.0), yaw: 0.0, cell: 3, style: 0 });
        for k in self.signs.len() - 4..self.signs.len() {
            let p = self.signs[k].p;
            self.add_prop(Look::Sign(k as u16), Obstacle::Post, p, 0.05, 0.0, 1.0);
        }

        // --- School building and outbuildings.
        self.buildings.push((v2(0.0, 94.5), v2(27.0, 7.5), 8.4, 0));
        self.buildings.push((v2(-72.0, 93.0), v2(13.0, 6.5), 5.2, 1));
        self.buildings.push((v2(78.0, 93.0), v2(18.0, 7.0), 6.4, 2));
        for (c, h, _, _) in self.buildings.clone() {
            self.obbs.push(Obb { c, ax: v2(1.0, 0.0), hu: h.x, hw: h.z, kind: Obstacle::Building, inv_mass: 0.0, id: NO_ID });
        }
        // Perimeter fence.
        let (x0, x1, z0, z1) = (LOT_X0, LOT_X1, LOT_Z0, LOT_Z1);
        let t = 0.12;
        self.obbs.push(Obb { c: v2(0.0, z0), ax: v2(1.0, 0.0), hu: (x1 - x0) * 0.5, hw: t, kind: Obstacle::Fence, inv_mass: 0.0, id: NO_ID });
        self.obbs.push(Obb { c: v2(0.0, z1), ax: v2(1.0, 0.0), hu: (x1 - x0) * 0.5, hw: t, kind: Obstacle::Fence, inv_mass: 0.0, id: NO_ID });
        self.obbs.push(Obb { c: v2(x0, (z0 + z1) * 0.5), ax: v2(1.0, 0.0), hu: t, hw: (z1 - z0) * 0.5, kind: Obstacle::Fence, inv_mass: 0.0, id: NO_ID });
        // The east side has the gate.
        let (g0, g1) = (GATE_Z - GATE_HALF, GATE_Z + GATE_HALF);
        self.obbs.push(Obb { c: v2(x1, (z0 + g0) * 0.5), ax: v2(1.0, 0.0), hu: t, hw: (g0 - z0) * 0.5, kind: Obstacle::Fence, inv_mass: 0.0, id: NO_ID });
        self.obbs.push(Obb { c: v2(x1, (g1 + z1) * 0.5), ax: v2(1.0, 0.0), hu: t, hw: (z1 - g1) * 0.5, kind: Obstacle::Fence, inv_mass: 0.0, id: NO_ID });

        // --- Street lamps along the south straight and apron.
        for x in [-92.0f32, -62.0, 62.0, 92.0] {
            self.lamps.push((v2(x, LOOP_Z + HW_MAIN + 1.6), 0.0));
        }
        for x in [-40.0f32, -14.0, 14.0, 40.0] {
            self.lamps.push((v2(x, 85.5), 0.0));
        }
        for z in [-45.0f32, -15.0, 15.0, 45.0] {
            self.lamps.push((v2(-LOOP_X - HW_MAIN - 1.6, z), -90.0 * DEG));
            self.lamps.push((v2(LOOP_X + HW_MAIN + 1.6, z), 90.0 * DEG));
        }
        for x in [-90.0f32, -30.0, 30.0, 90.0] {
            self.lamps.push((v2(x, -LOOP_Z - HW_MAIN - 1.6), 180.0 * DEG));
        }
        for (p, yaw) in self.lamps.clone() {
            self.add_prop(Look::Lamp, Obstacle::Post, p, 0.09, yaw, 1.0);
        }

        // --- Trees: scattered on the grass, kept clear of tarmac.
        let mut rng = Rng(0x9e37_79b9);
        let mut tries = 0;
        while self.trees.len() < 170 && tries < 8000 {
            tries += 1;
            let p = v2(rng.range(LOT_X0 + 3.0, LOT_X1 - 3.0), rng.range(LOT_Z0 + 3.0, LOT_Z1 - 3.0));
            let inside_loop = p.x.abs() < LOOP_X - HW_MAIN - 3.0 && p.z.abs() < LOOP_Z - HW_MAIN - 3.0;
            // Fewer trees inside the practice area so the courses stay visible.
            if inside_loop && rng.f() < 0.72 {
                continue;
            }
            if self.near_tarmac(p, 3.2) {
                continue;
            }
            if hill_height(p) > 0.01 || (p.z - XING_Z).abs() < 4.0 && (p.x - R4_X).abs() < 20.0 {
                continue;
            }
            if self.buildings.iter().any(|(c, h, _, _)| (p.x - c.x).abs() < h.x + 3.0 && (p.z - c.z).abs() < h.z + 3.0) {
                continue;
            }
            if self.trees.iter().any(|t| t.p.dist(p) < 4.5) {
                continue;
            }
            if self.circles.iter().any(|c| c.p.dist(p) < 2.5) || self.props.iter().any(|c| c.home.dist(p) < 2.5) {
                continue;
            }
            let kind = (rng.next_u32() % 3) as u8;
            self.trees.push(Tree { p, scale: rng.range(0.8, 1.35), kind });
        }
        for (k, t) in self.trees.clone().iter().enumerate() {
            let h = (t.p.x * 12.9898 + t.p.z * 78.233).sin() * 43758.547;
            let yaw = (h - h.floor()) * TAU;
            self.add_prop(Look::Tree(k as u16), Obstacle::Tree, t.p, crate::course::tree_radius(t.kind) * t.scale, yaw, t.scale);
        }

        // --- Cones marking the stop areas used by lessons.
        for z in [HILL_STOP.0, HILL_STOP.1] {
            self.cones.push(v2(R3_X + HW_SUB + 0.45, z));
        }
        for p in self.cones.clone() {
            self.add_prop(Look::Cone, Obstacle::Cone, p, 0.16, 0.0, 1.0);
        }
    }

    /// The diamonds 30 m and 50 m before each crosswalk, in the lane that leads to it, where
    /// that lane runs straight and clear of junctions and other road paint.
    fn paint_diamonds(&mut self) {
        let mut out = Vec::new();
        for (ci, cw) in self.crosswalks.iter().enumerate() {
            let hw = cw.half + 0.2;
            let lane = hw * 0.5;
            for sgn in [1.0f32, -1.0] {
                let d = cw.f() * sgn;
                let l = d.left();
                let mut last: Option<f32> = None;
                // 30 m and 50 m before; where that spot is taken, the nearest free one close by.
                for (dist, tries) in [(30.0f32, [0.0f32, -3.0, 3.0, -6.0, 6.0, -9.0]), (50.0, [0.0, -4.0, 4.0, -8.0, 8.0, -12.0])] {
                    for off in tries {
                        let at = dist + off;
                        if last.is_some_and(|x| at - x < 12.0) {
                            continue;
                        }
                        let q = cw.p - d * (at + CROSSWALK_HD) + l * lane;
                        if self.diamond_fits(ci, q, d, lane) {
                            out.push((q, d.yaw()));
                            last = Some(at);
                            break;
                        }
                    }
                    if last.is_none() {
                        // Without the first one, no second one either.
                        break;
                    }
                }
            }
        }
        self.diamonds = out;
    }

    /// A diamond fits where the lane runs straight on plain road with nothing else painted
    /// near, and no other crosswalk comes first.
    fn diamond_fits(&self, ci: usize, q: V2, d: V2, lane: f32) -> bool {
        let l = d.left();
        let cw = &self.crosswalks[ci];
        for k in -4..=4 {
            let a = q + d * k as f32;
            for o in [-lane + 0.2, 0.0, lane - 0.2, -lane * 3.0 + 0.4] {
                if self.ground(a + l * o).surf != Surf::Road {
                    return false;
                }
            }
            for o in [lane + 1.6, -lane * 3.0 - 1.6] {
                if self.ground(a + l * o).surf == Surf::Road {
                    return false;
                }
            }
        }
        let clear = |p: V2| p.dist(q) > 9.0;
        let reach = (cw.p - q).dot(d);
        let between = |p: V2| {
            let t = (p - q).dot(d);
            t > 0.0 && t < reach && ((p - q) - d * t).len() < 6.0
        };
        self.stop_lines.iter().all(|s| clear(s.p))
            && self.crosswalks.iter().enumerate().all(|(k, c)| k == ci || (clear(c.p) && !between(c.p)))
            && self.signs.iter().all(|s| s.style != 2 || clear(s.p))
    }

    pub(crate) fn add_prop(&mut self, look: Look, kind: Obstacle, p: V2, r: f32, yaw: f32, scale: f32) {
        self.props.push(Prop::new(look, kind, p, r, yaw, scale));
    }

    /// Everything that was knocked about goes back where it stood.
    pub fn reset_props(&mut self) {
        for p in &mut self.props {
            p.reset();
        }
    }

    /// True when the point is on any tarmac surface (road, apron, bay, fillet).
    pub fn on_tarmac(&self, p: V2) -> bool {
        let mut e = f32::MAX;
        for r in &self.roads {
            if r.classify(p, &mut e) == 1 {
                return true;
            }
        }
        for r in &self.rects {
            if r.contains(p) {
                return true;
            }
        }
        self.fillets.iter().any(|f| f.contains(p))
    }

    /// True when tarmac lies within roughly `m` metres of the point.
    pub fn near_tarmac(&self, p: V2, m: f32) -> bool {
        if self.on_tarmac(p) {
            return true;
        }
        for k in 0..8 {
            let a = k as f32 * (TAU / 8.0);
            if self.on_tarmac(p + v2(a.cos(), a.sin()) * m) {
                return true;
            }
        }
        false
    }

    /// Surface type and height at a ground position.
    pub fn ground(&self, p: V2) -> Ground {
        let mut edge = f32::MAX;
        let mut curb = false;
        for r in &self.roads {
            match r.classify(p, &mut edge) {
                1 => {
                    let h = if r.hill { hill_profile(p.z) } else { 0.0 };
                    return Ground { h, surf: Surf::Road };
                }
                2 => curb = true,
                _ => {}
            }
        }
        let mut sidewalk = false;
        for r in &self.rects {
            if r.contains(p) {
                if r.surf == Surf::Road {
                    return Ground { h: 0.0, surf: Surf::Road };
                }
                sidewalk = true;
            } else if let Some(d) = r.curb_band(p) {
                curb = true;
                edge = edge.min(d);
            }
        }
        for f in &self.fillets {
            if f.contains(p) {
                return Ground { h: 0.0, surf: Surf::Road };
            }
        }
        if sidewalk {
            return Ground { h: SIDEWALK_H, surf: Surf::Sidewalk };
        }
        if curb {
            let up = smoothstep(0.0, 0.035, edge);
            let down = 1.0 - smoothstep(CURB_W - 0.035, CURB_W, edge);
            return Ground { h: CURB_H * up * down, surf: Surf::Curb };
        }
        Ground { h: hill_height(p), surf: Surf::Grass }
    }

    /// Ground height only.
    #[inline]
    pub fn height(&self, p: V2) -> f32 {
        self.ground(p).h
    }

    /// Approximate surface normal by finite differences.
    pub fn normal(&self, p: V2) -> V3 {
        let e = 0.25;
        let hx = self.height(p + v2(e, 0.0)) - self.height(p - v2(e, 0.0));
        let hz = self.height(p + v2(0.0, e)) - self.height(p - v2(0.0, e));
        v3(-hx / (2.0 * e), 1.0, -hz / (2.0 * e)).norm()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn layout_is_consistent() {
        let c = Course::build();
        // The S-curve leaves R2 heading north and arrives on the north straight.
        assert!((c.s_exit.z + LOOP_Z).abs() < 1e-3);
        assert!(c.s_exit.x > S_X + 10.0);
        assert!((c.ls_exit.z + LOOP_Z).abs() < 1e-3);
        assert!((c.crank_exit.x - (CRANK_X + CRANK_MID)).abs() < 1e-3);
        // Surfaces.
        assert_eq!(c.ground(v2(0.0, 0.0)).surf, Surf::Road);
        assert_eq!(c.ground(v2(30.0, LOOP_Z + 1.75)).surf, Surf::Road);
        assert_eq!(c.ground(v2(104.0, -15.0)).surf, Surf::Grass);
        // Kerb just outside the S-curve entry straight, road inside it.
        assert_eq!(c.ground(v2(S_X, R2_Z - 6.0)).surf, Surf::Road);
        assert_eq!(c.ground(v2(S_X - HW_S - 0.1, R2_Z - 7.0)).surf, Surf::Curb);
        assert_eq!(c.ground(v2(S_X - HW_S - 0.6, R2_Z - 7.0)).surf, Surf::Grass);
        // Hill crest height and flat approach.
        assert!((c.height(v2(R3_X, HILL_Z0 + HILL_RAMP + 2.0)) - HILL_H).abs() < 1e-3);
        assert!(c.height(v2(R3_X, 5.0)).abs() < 1e-6);
        // Hill gradient stays near 10 %.
        let mut max_g: f32 = 0.0;
        let mut z = HILL_Z0;
        while z < HILL_Z0 + HILL_RAMP {
            max_g = max_g.max((hill_profile(z + 0.1) - hill_profile(z)) / 0.1);
            z += 0.1;
        }
        assert!(max_g > 0.08 && max_g < 0.13, "gradient {max_g}");
        // Outer crank corner is square (tarmac), inner corner is not.
        let j = v2(CRANK_X, R2_Z - CRANK_LEG);
        assert_eq!(c.ground(j + v2(-HW_CRANK + 0.05, -HW_CRANK + 0.05)).surf, Surf::Road);
        assert_ne!(c.ground(j + v2(HW_CRANK + 0.4, HW_CRANK + 0.4)).surf, Surf::Road);
        assert!(c.poles.len() > 30);
        assert!(c.trees.len() > 80);
    }

    #[test]
    fn rounded_path_is_tangent() {
        let p = rounded_path(&[(0.0, 0.0, 0.0), (0.0, -20.0, 5.0), (-20.0, -20.0, 0.0)], 0.5);
        // Starts going north, ends going west.
        assert!((p[1] - p[0]).norm().dist(v2(0.0, -1.0)) < 1e-3);
        let n = p.len();
        assert!((p[n - 1] - p[n - 2]).norm().dist(v2(-1.0, 0.0)) < 1e-2);
        // Stays inside the corner.
        assert!(p.iter().all(|q| q.x <= 1e-3 && q.z >= -20.0 - 1e-3));
    }
}

/// Trunk radius at bumper height of each kind of tree, matching the models: zelkova, cedar, cherry.
pub fn tree_radius(kind: u8) -> f32 {
    [0.17, 0.16, 0.19][kind.min(2) as usize]
}
