//! The town around the driving school: a ring road outside the fence with a gate on the
//! east side, avenues and side streets out to the foot of the hills, houses, flats, shops,
//! a convenience store, rice paddies to the north, utility poles with their wires and
//! street trees. Everything outside is drivable through the gate.

use crate::course::*;
use crate::math::*;
use crate::props::Look;

/// Ring road centre line, just outside the fence.
pub const RING_X: f32 = 146.0;
pub const RING_Z0: f32 = -86.0;
pub const RING_Z1: f32 = 114.0;
const RING_R: f32 = 14.0;
const HW_TOWN: f32 = 3.5;
const HW_SIDE: f32 = 3.0;
const WALK_W: f32 = 2.5;
/// Gate in the east fence, centred on the main east-west road.
pub const GATE_Z: f32 = 0.0;
pub const GATE_HALF: f32 = 5.0;
/// Nothing is built beyond this radius: the hills begin.
pub const TOWN_R: f32 = 314.0;
const OUTER_X: f32 = 225.0;
const NORTH_Z: f32 = -165.0;
const SOUTH_Z: f32 = 190.0;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    House,
    Flats,
    Shop,
    Store,
    Farm,
    Shed,
}

#[derive(Clone, Copy, Debug)]
pub struct House {
    pub c: V2,
    /// Heading of the front (the side facing the street).
    pub yaw: f32,
    pub w: f32,
    pub d: f32,
    /// Eave height.
    pub h: f32,
    pub kind: Kind,
    pub tone: u8,
}

#[derive(Clone, Default, Debug)]
pub struct Town {
    pub houses: Vec<House>,
    pub paddies: Vec<[V2; 4]>,
    pub poles: Vec<V2>,
    /// Spans between utility poles.
    pub wires: Vec<(usize, usize)>,
    /// Driveways: road edge point, house front point, half width.
    pub drives: Vec<(V2, V2, f32)>,
    /// Painted parking lines: centre, direction, half length.
    pub lines: Vec<(V2, V2, f32)>,
    /// First road index that belongs to the town.
    pub road0: usize,
}

fn chord(r: f32, along: f32) -> f32 {
    (r * r - along * along).max(0.0).sqrt()
}

/// Roads, junctions and pavements. Runs before the school's features so its trees keep
/// clear of the gate road.
pub fn roads(c: &mut Course) {
    c.town.road0 = c.roads.len();
    let r = RING_R;
    let mut t = Turtle::new(v2(0.0, RING_Z1), 90.0 * DEG);
    let span_z = RING_Z1 - RING_Z0;
    t.fwd(RING_X - r).arc(r, -90.0);
    t.fwd(span_z - 2.0 * r).arc(r, -90.0);
    t.fwd(2.0 * (RING_X - r)).arc(r, -90.0);
    t.fwd(span_z - 2.0 * r).arc(r, -90.0);
    t.fwd(RING_X - r);
    c.roads.push(Road::new(t.pts, HW_TOWN, false, Lines::TwoLane, true));

    let line = |c: &mut Course, a: V2, b: V2, hw: f32| {
        c.roads.push(Road::new(vec![a, b], hw, false, Lines::TwoLane, false));
    };
    // Gate road: from the school's loop out through the east fence to the ring.
    line(c, v2(120.0, GATE_Z), v2(RING_X, GATE_Z), 3.25);
    // Avenues east and west, main street south of the school, farm road north.
    line(c, v2(RING_X, 0.0), v2(chord(TOWN_R, 0.0), 0.0), HW_TOWN);
    line(c, v2(-RING_X, 0.0), v2(-chord(TOWN_R, 0.0), 0.0), HW_TOWN);
    line(c, v2(0.0, RING_Z1), v2(0.0, chord(TOWN_R, 0.0)), HW_TOWN);
    line(c, v2(0.0, RING_Z0), v2(0.0, -chord(TOWN_R, 0.0)), HW_SIDE);
    // Outer streets.
    for x in [-OUTER_X, OUTER_X] {
        let zr = chord(TOWN_R - 6.0, x);
        line(c, v2(x, -zr), v2(x, zr), HW_SIDE);
    }
    let xs = chord(TOWN_R - 6.0, SOUTH_Z);
    line(c, v2(-xs, SOUTH_Z), v2(xs, SOUTH_Z), HW_SIDE);
    let xn = chord(TOWN_R - 6.0, NORTH_Z);
    line(c, v2(-xn, NORTH_Z), v2(xn, NORTH_Z), HW_SIDE);

    // Junction corners.
    let north = 0.0;
    let east = -90.0 * DEG;
    c.junction(v2(RING_X, 0.0), north, HW_TOWN, HW_TOWN, [true, true, true, true], 6.0);
    c.junction(v2(-RING_X, 0.0), north, HW_TOWN, HW_TOWN, [true, true, true, false], 6.0);
    c.junction(v2(0.0, RING_Z1), east, HW_TOWN, HW_TOWN, [true, true, false, true], 6.0);
    c.junction(v2(0.0, RING_Z0), east, HW_TOWN, HW_SIDE, [true, true, true, false], 5.0);
    for x in [-OUTER_X, OUTER_X] {
        c.junction(v2(x, 0.0), north, HW_SIDE, HW_TOWN, [true, true, true, true], 5.0);
        c.junction(v2(x, SOUTH_Z), north, HW_SIDE, HW_SIDE, [true, true, true, true], 5.0);
        c.junction(v2(x, NORTH_Z), north, HW_SIDE, HW_SIDE, [true, true, true, true], 5.0);
    }
    c.junction(v2(0.0, SOUTH_Z), north, HW_TOWN, HW_SIDE, [true, true, true, true], 5.0);
    c.junction(v2(0.0, NORTH_Z), north, HW_SIDE, HW_SIDE, [true, true, true, true], 5.0);

    // Pavements on the outer side of the ring and both sides of the main street.
    let walk = |c: &mut Course, x0: f32, x1: f32, z0: f32, z1: f32| {
        c.rects.push(Rect {
            c: v2((x0 + x1) * 0.5, (z0 + z1) * 0.5),
            ax: v2(1.0, 0.0),
            hu: (x1 - x0) * 0.5,
            hw: (z1 - z0) * 0.5,
            surf: Surf::Sidewalk,
            curb: 0,
        });
    };
    let (e, w) = (HW_TOWN, WALK_W);
    let straight_x = RING_X - r;
    let gap = HW_TOWN + 7.0;
    for (a, b) in [(-straight_x, -gap), (gap, straight_x)] {
        walk(c, a, b, RING_Z1 + e, RING_Z1 + e + w);
    }
    walk(c, -straight_x, -gap, RING_Z0 - e - w, RING_Z0 - e);
    walk(c, gap, straight_x, RING_Z0 - e - w, RING_Z0 - e);
    for sx in [-1.0f32, 1.0] {
        let x = sx * (RING_X + e);
        let (x0, x1) = if sx > 0.0 { (x, x + w) } else { (x - w, x) };
        walk(c, x0, x1, RING_Z0 + r, -gap);
        walk(c, x0, x1, gap, RING_Z1 - r);
        for (z0, z1) in [(RING_Z1 + e + 7.0, SOUTH_Z - gap), (SOUTH_Z + gap, chord(TOWN_R, 0.0) - 6.0)] {
            let xm = sx * (e + w * 0.5);
            walk(c, xm - w * 0.5, xm + w * 0.5, z0, z1);
        }
    }
    // A crossing in front of the gate.
    c.crosswalks.push(Crosswalk { p: v2(RING_X + 9.5, 0.0), yaw: 90.0 * DEG, half: HW_TOWN - 0.2, group: -1 });
    // Crossings between junctions: on the main street and on the east avenue.
    c.crosswalks.push(Crosswalk { p: v2(0.0, 152.0), yaw: 0.0, half: HW_TOWN - 0.2, group: -1 });
    c.crosswalks.push(Crosswalk { p: v2(186.0, 0.0), yaw: 90.0 * DEG, half: HW_TOWN - 0.2, group: -1 });
}

/// Everything standing in the town. Runs after the school's own features.
pub fn features(c: &mut Course) {
    let mut rng = Rng(0x70a1_5eed);
    let lot = |p: V2, m: f32| p.x > LOT_X0 - m && p.x < LOT_X1 + m && p.z > LOT_Z0 - m && p.z < LOT_Z1 + m;
    let road0 = c.town.road0;

    // --- Utility poles on one side of every town road, every 30 m or so.
    for ri in road0..c.roads.len() {
        let road = c.roads[ri].clone();
        let total = road.length();
        let side = if ri % 2 == 0 { 1.0 } else { -1.0 };
        let mut s = 6.0;
        let mut prev: Option<usize> = None;
        while s < total - 2.0 {
            let (p, d) = road.at(s);
            let q = p + d.left() * (side * (road.hw + if ri == road0 { WALK_W + 0.4 } else { 1.0 }));
            let ok = !c.on_tarmac(q) && !lot(q, 1.0) && q.len() < TOWN_R && c.town.poles.iter().all(|o| o.dist(q) > 12.0);
            if ok {
                let k = c.town.poles.len();
                c.town.poles.push(q);
                c.circles.push(Circle { p: q, r: 0.17, kind: Obstacle::Post });
                if let Some(j) = prev {
                    if c.town.poles[j].dist(q) < 45.0 {
                        c.town.wires.push((j, k));
                    }
                }
                prev = Some(k);
            } else {
                prev = None;
            }
            s += 31.0;
        }
    }

    // --- The convenience store across the ring from the gate, with its car park.
    {
        let (cx, cz) = (RING_X + HW_TOWN + 24.0, 21.0);
        let h = House { c: v2(cx, cz), yaw: 0.0, w: 20.0, d: 12.0, h: 4.4, kind: Kind::Store, tone: 0 };
        place(c, h);
        c.rects.push(Rect { c: v2(cx, 9.25), ax: v2(1.0, 0.0), hu: 13.0, hw: 5.75, surf: Surf::Road, curb: 0 });
        for i in 0..9 {
            let x = cx - 11.0 + i as f32 * 2.75;
            c.town.lines.push((v2(x, 12.5), v2(0.0, 1.0), 2.4));
        }
    }

    // --- Rice paddies north of the school, between the farm roads.
    {
        let (cw, ch) = (30.0f32, 20.0f32);
        let mut z = RING_Z0 - HW_TOWN - 12.0;
        while z - ch > -TOWN_R {
            let mut x = -TOWN_R;
            while x + cw < TOWN_R {
                let cs = [v2(x + 1.0, z - 1.0), v2(x + cw - 1.0, z - 1.0), v2(x + cw - 1.0, z - ch + 1.0), v2(x + 1.0, z - ch + 1.0)];
                let mid = v2(x + cw * 0.5, z - ch * 0.5);
                let clear = cs.iter().all(|p| p.len() < TOWN_R - 8.0 && !c.near_tarmac(*p, 2.0)) && !c.near_tarmac(mid, 4.0);
                if clear && rng.f() < 0.86 {
                    c.town.paddies.push(cs);
                }
                x += cw;
            }
            z -= ch;
        }
    }

    // --- Houses along the streets, facing them.
    for ri in road0..c.roads.len() {
        let road = c.roads[ri].clone();
        let total = road.length();
        for side in [-1.0f32, 1.0] {
            // The ring's inner side is the school fence.
            if ri == road0 && side < 0.0 {
                continue;
            }
            let mut s = 8.0;
            while s < total - 8.0 {
                let (p, d) = road.at(s);
                let out = d.left() * side;
                let north = p.z < RING_Z0 - 10.0;
                let main = (p.x.abs() < 1.0 && p.z > RING_Z1) || (p.z.abs() < 1.0 && p.x.abs() > RING_X && p.x.abs() < OUTER_X);
                let walk = if ri == road0 || (p.x.abs() < 1.0 && p.z > RING_Z1) { WALK_W } else { 0.0 };
                let roll = rng.f();
                let (kind, w, dd, h) = if north {
                    if roll < 0.55 {
                        s += 22.0;
                        continue;
                    }
                    (Kind::Farm, rng.range(11.0, 14.0), rng.range(9.0, 11.0), rng.range(3.0, 3.4))
                } else if main && roll < 0.7 {
                    (Kind::Shop, rng.range(8.0, 12.0), rng.range(9.0, 12.0), 3.2 * (2.0 + (rng.f() * 2.0).floor()))
                } else if roll < 0.2 {
                    (Kind::Flats, rng.range(16.0, 24.0), rng.range(9.0, 11.0), 3.0 * (3.0 + (rng.f() * 3.0).floor()))
                } else {
                    (Kind::House, rng.range(8.0, 10.5), rng.range(8.0, 10.0), rng.range(5.4, 6.0))
                };
                let set = road.hw + walk + if kind == Kind::Shop { 0.6 } else { rng.range(3.0, 5.0) };
                let ctr = p + out * (set + dd * 0.5);
                let h = House { c: ctr, yaw: (-out).yaw(), w, d: dd, h, kind, tone: (rng.next_u32() % 6) as u8 };
                if fits(c, &h, &lot) {
                    place(c, h);
                    if kind == Kind::House || kind == Kind::Farm {
                        // Driveway to the street, and maybe a shed out the back.
                        let edge = p + out * (road.hw + walk);
                        let front = ctr - out * (dd * 0.5) + d * (w * 0.5 - 1.6);
                        let e2 = edge + d * (w * 0.5 - 1.6);
                        c.town.drives.push((e2, front, 1.3));
                        if kind == Kind::Farm {
                            let sh = House { c: ctr + out * (dd * 0.5 + 5.0) + d * 3.0, yaw: (-out).yaw(), w: 7.0, d: 5.0, h: 3.0, kind: Kind::Shed, tone: 0 };
                            if fits(c, &sh, &lot) {
                                place(c, sh);
                            }
                        }
                    }
                }
                s += w + if kind == Kind::Shop { 0.4 } else { rng.range(2.5, 5.0) };
            }
        }
    }

    // --- Street trees on the pavements and in some gardens.
    let mut trees: Vec<(V2, u8, f32)> = Vec::new();
    for rc in c.rects.clone() {
        if rc.surf != Surf::Sidewalk || lot(rc.c, -1.0) {
            continue;
        }
        let along = if rc.hu > rc.hw { v2(1.0, 0.0) } else { v2(0.0, 1.0) };
        let len = rc.hu.max(rc.hw);
        let mut s = -len + 6.0;
        while s < len - 4.0 {
            let p = rc.c + along * s;
            trees.push((p, if rc.c.x.abs() < 10.0 { 2 } else { 0 }, rng.range(0.85, 1.1)));
            s += 16.0;
        }
    }
    for h in c.town.houses.clone() {
        if h.kind == Kind::House && rng.f() < 0.35 {
            let f = V2::from_yaw(h.yaw);
            let p = h.c - f * (h.d * 0.5 + 2.6) + f.left() * rng.range(-h.w * 0.4, h.w * 0.4);
            trees.push((p, (rng.next_u32() % 3) as u8, rng.range(0.7, 1.0)));
        }
    }
    // Copses at the foot of the hills.
    for _ in 0..200 {
        let a = rng.range(0.0, TAU);
        let r = rng.range(TOWN_R - 40.0, TOWN_R + 6.0);
        let p = v2(a.cos(), a.sin()) * r;
        trees.push((p, if rng.f() < 0.6 { 1 } else { 0 }, rng.range(0.9, 1.4)));
    }
    for (p, kind, scale) in trees {
        let clear = !c.near_tarmac(p, 1.2)
            && c.town.houses.iter().all(|h| h.c.dist(p) > h.w.max(h.d) * 0.5 + 2.0)
            && c.town.poles.iter().all(|q| q.dist(p) > 2.5)
            && c.trees.iter().all(|t| t.p.dist(p) > 4.0)
            && !lot(p, 2.0);
        // Pavement trees stand on the pavement itself.
        let on_walk = c.rects.iter().any(|r| r.surf == Surf::Sidewalk && r.contains(p));
        if !(clear || on_walk && c.trees.iter().all(|t| t.p.dist(p) > 4.0)) {
            continue;
        }
        let k = c.trees.len();
        c.trees.push(Tree { p, scale, kind });
        let hh = (p.x * 12.9898 + p.z * 78.233).sin() * 43758.547;
        c.add_prop(Look::Tree(k as u16), Obstacle::Tree, p, tree_radius(kind) * scale, (hh - hh.floor()) * TAU, scale);
    }
}

/// Room for a building: off the tarmac, clear of the school, other buildings and poles.
fn fits(c: &Course, h: &House, lot: &dyn Fn(V2, f32) -> bool) -> bool {
    let f = V2::from_yaw(h.yaw);
    let l = f.left();
    let corners = [
        h.c + f * (h.d * 0.5) + l * (h.w * 0.5),
        h.c + f * (h.d * 0.5) - l * (h.w * 0.5),
        h.c - f * (h.d * 0.5) - l * (h.w * 0.5),
        h.c - f * (h.d * 0.5) + l * (h.w * 0.5),
    ];
    // Shops stand right at the back of the pavement.
    let m = if h.kind == Kind::Shop { 0.3 } else { 1.5 };
    if corners.iter().any(|p| p.len() > TOWN_R - 4.0 || lot(*p, 3.0) || c.near_tarmac(*p, m)) {
        return false;
    }
    if c.near_tarmac(h.c, (h.w.min(h.d) * 0.5).max(1.0)) {
        return false;
    }
    let r = (h.w * h.w + h.d * h.d).sqrt() * 0.5;
    if c.town.poles.iter().any(|p| p.dist(h.c) < r + 0.8) {
        return false;
    }
    !c.town.houses.iter().any(|o| {
        let ro = (o.w * o.w + o.d * o.d).sqrt() * 0.5;
        o.c.dist(h.c) < (r + ro) * 0.82 + 1.0
    })
}

fn place(c: &mut Course, h: House) {
    c.obbs.push(Obb { c: h.c, ax: V2::from_yaw(h.yaw), hu: h.d * 0.5, hw: h.w * 0.5, kind: Obstacle::Building, inv_mass: 0.0, id: NO_ID });
    c.town.houses.push(h);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn town_is_built() {
        let c = Course::build();
        let t = &c.town;
        let count = |k: Kind| t.houses.iter().filter(|h| h.kind == k).count();
        eprintln!(
            "houses {} flats {} shops {} farms {} store {} paddies {} poles {} wires {} trees {}",
            count(Kind::House), count(Kind::Flats), count(Kind::Shop), count(Kind::Farm), count(Kind::Store),
            t.paddies.len(), t.poles.len(), t.wires.len(), c.trees.len()
        );
        assert!(count(Kind::House) > 60 && count(Kind::Store) == 1 && t.paddies.len() > 20);
        // The gate road is tarmac all the way through the fence, and nothing stands on it.
        for x in [125.0f32, 138.0, 143.0] {
            assert!(c.on_tarmac(v2(x, GATE_Z)));
        }
        assert!(t.houses.iter().all(|h| !c.on_tarmac(h.c)));
        let world = crate::world_mesh::build_world(&c);
        eprintln!("world {} verts {} tris", world.v.len(), world.i.len() / 3);
    }
}
