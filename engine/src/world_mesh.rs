//! Static world geometry generated from the course description.

use crate::course::*;
use crate::math::*;
use crate::mesh::*;
use crate::props::Look;
use crate::town::{House, Kind, GATE_HALF, GATE_Z};

/// Visual offset of the grass plane below the road surface.
pub const GRASS_Y: f32 = -0.035;
/// Height the trees stand on (the grass).
pub const TREE_Y: f32 = GRASS_Y;
const LINE_Y: f32 = 0.018;
const WHITE: u32 = rgb(236, 236, 230);
const YELLOW: u32 = rgb(240, 196, 40);
const ASPHALT: u32 = rgb(74, 76, 82);
const CONCRETE: u32 = rgb(186, 184, 176);

/// Atlas items: (column, row, width, height) in an 8 x 8 cell grid.
pub const ATLAS_GRID: f32 = 8.0;
pub const ATLAS: [(u8, u8, u8, u8); 18] = [
    (0, 0, 2, 2), // 0 stop sign
    (2, 0, 4, 2), // 1 "stop" road paint
    (0, 2, 2, 2), // 2 speed limit 40
    (2, 2, 2, 2), // 3 slow sign
    (4, 2, 2, 2), // 4 level-crossing warning
    (6, 0, 2, 1), // 5 learner plate
    (6, 1, 2, 1), // 6 number plate
    (6, 2, 2, 2), // 7 crossbuck
    (0, 4, 4, 1), // 8 S-curve board
    (4, 4, 4, 1), // 9 crank board
    (0, 5, 4, 1), // 10 hill board
    (4, 5, 4, 1), // 11 crossing board
    (0, 6, 4, 1), // 12 turn-around board
    (4, 6, 4, 1), // 13 parallel-parking board
    (0, 7, 8, 1), // 14 school name
    (4, 3, 2, 1), // 15 start/goal board
    (6, 3, 1, 1), // 16 arrow paint
    (7, 3, 1, 1), // 17 P mark
];

/// uv rectangle (u0, v0, u1, v1) of an atlas item.
pub fn atlas_uv(cell: u8) -> (f32, f32, f32, f32) {
    let (c, r, w, h) = ATLAS[cell as usize];
    (
        c as f32 / ATLAS_GRID,
        r as f32 / ATLAS_GRID,
        (c + w) as f32 / ATLAS_GRID,
        (r + h) as f32 / ATLAS_GRID,
    )
}

/// Textured quad from the atlas. Corners: bottom-left, bottom-right, top-right, top-left
/// as seen from the front.
pub fn atlas_quad(m: &mut Mesh, p: [V3; 4], cell: u8, rough: f32) {
    let (u0, v0, u1, v1) = atlas_uv(cell);
    let c = [uv_col(u0, v1, 255), uv_col(u1, v1, 255), uv_col(u1, v0, 255), uv_col(u0, v0, 255)];
    m.quad_c(p, c, mat(rough, 0.0, 0.0, kind::ATLAS));
}

fn road_y(road: &Road, p: V2) -> f32 {
    if road.hill {
        hill_profile(p.z)
    } else {
        0.0
    }
}

/// Is the point covered by tarmac other than road `skip`?
fn covered_by_other(c: &Course, p: V2, skip: usize) -> bool {
    let mut e = f32::MAX;
    for (i, r) in c.roads.iter().enumerate() {
        if i != skip && r.classify(p, &mut e) == 1 {
            return true;
        }
    }
    c.rects.iter().any(|r| r.contains(p)) || c.fillets.iter().any(|f| f.contains(p))
}

/// Paint a line along a road at a lateral offset, optionally dashed, clipped at junctions.
fn paint_along(m: &mut Mesh, c: &Course, ri: usize, off: f32, width: f32, dash: Option<(f32, f32)>, col: u32) {
    let road = &c.roads[ri];
    let total = road.length();
    let mt = mat(0.75, 0.0, 0.0, kind::PAINTLINE);
    let step = 0.5;
    // Current run: start pair, end pair, direction.
    let mut run: Option<(V3, V3, V3, V3, V2)> = None;
    let flush = |m: &mut Mesh, run: &mut Option<(V3, V3, V3, V3, V2)>| {
        if let Some((a0, a1, b0, b1, _)) = run.take() {
            // Stored as (start right, start left, end right, end left).
            m.quad_n(a1, a0, b0, b1, V3::UP, col, mt);
        }
    };
    let mut s = 0.0;
    while s < total - 1e-3 {
        let e = (s + step).min(total);
        let mid = (s + e) * 0.5;
        let on = match dash {
            Some((a, b)) => (mid % (a + b)) < a,
            None => true,
        };
        let (pm, dm) = road.at(mid);
        let centre = pm + dm.left() * off;
        if !on || covered_by_other(c, centre, ri) {
            flush(m, &mut run);
            s = e;
            continue;
        }
        let (p0, d0) = road.at(s);
        let (p1, d1) = road.at(e - 1e-4);
        let mk = |p: V2, d: V2, side: f32| {
            let q = p + d.left() * (off + side * width * 0.5);
            q.v3(road_y(road, q) + LINE_Y)
        };
        let (s0l, s0r, s1l, s1r) = (mk(p0, d0, 1.0), mk(p0, d0, -1.0), mk(p1, d1, 1.0), mk(p1, d1, -1.0));
        let straight = d0.dot(d1) > 0.99999 && !road.hill;
        match &mut run {
            Some(r) if straight && r.4.dot(d0) > 0.99999 && (s1r - r.0).len() < 12.0 => {
                r.2 = s1r;
                r.3 = s1l;
            }
            _ => {
                flush(m, &mut run);
                run = Some((s0r, s0l, s1r, s1l, d0));
                if !straight {
                    flush(m, &mut run);
                }
            }
        }
        s = e;
    }
    flush(m, &mut run);
}

/// Kerb along one side of a road (side = +1 left, -1 right).
fn kerb_along(m: &mut Mesh, c: &Course, ri: usize, side: f32) {
    let road = &c.roads[ri];
    let inner = road.offset(side * road.hw);
    let outer = road.offset(side * (road.hw + CURB_W));
    let top = rgb(206, 204, 196);
    let face = rgb(170, 168, 160);
    let mt = mat(0.9, 0.0, 0.0, kind::CONCRETE);
    for i in 0..inner.len() - 1 {
        let (a0, a1, b0, b1) = (inner[i], inner[i + 1], outer[i], outer[i + 1]);
        let len = a0.dist(a1).max(b0.dist(b1));
        let n = (len / 0.6).ceil().max(1.0) as usize;
        for k in 0..n {
            let (t0, t1) = (k as f32 / n as f32, (k + 1) as f32 / n as f32);
            let (i0, i1) = (a0 + (a1 - a0) * t0, a0 + (a1 - a0) * t1);
            let (o0, o1) = (b0 + (b1 - b0) * t0, b0 + (b1 - b0) * t1);
            let mid = (i0 + i1 + o0 + o1) * 0.25;
            if c.on_tarmac(mid) {
                continue;
            }
            let (y0, y1) = (GRASS_Y, CURB_H);
            // Orientation: for the left side (side = +1) "outer" is to the left of travel.
            let (p, q, r, s) = if side > 0.0 { (i0, i1, o1, o0) } else { (i1, i0, o0, o1) };
            // Top (counter-clockwise from above).
            m.quad_n(p.v3(y1), q.v3(y1), r.v3(y1), s.v3(y1), V3::UP, top, mt);
            // Inner face (towards the road) and outer face.
            m.quad(p.v3(y0), q.v3(y0), q.v3(y1), p.v3(y1), face, mt);
            m.quad(r.v3(y0), s.v3(y0), s.v3(y1), r.v3(y1), face, mt);
        }
    }
}

fn kerb_box(m: &mut Mesh, c: &Course, a: V2, b: V2, out: V2) {
    let top = rgb(206, 204, 196);
    let face = rgb(170, 168, 160);
    let mt = mat(0.9, 0.0, 0.0, kind::CONCRETE);
    let len = a.dist(b);
    let n = (len / 0.6).ceil().max(1.0) as usize;
    for k in 0..n {
        let p0 = a + (b - a) * (k as f32 / n as f32);
        let p1 = a + (b - a) * ((k + 1) as f32 / n as f32);
        let mid = (p0 + p1) * 0.5 + out * (CURB_W * 0.5);
        if c.on_tarmac(mid) {
            continue;
        }
        let lo = v2(p0.x.min(p1.x).min((p0 + out * CURB_W).x).min((p1 + out * CURB_W).x), p0.z.min(p1.z).min((p0 + out * CURB_W).z).min((p1 + out * CURB_W).z));
        let hi = v2(p0.x.max(p1.x).max((p0 + out * CURB_W).x).max((p1 + out * CURB_W).x), p0.z.max(p1.z).max((p0 + out * CURB_W).z).max((p1 + out * CURB_W).z));
        m.box_mm3(lo.v3(GRASS_Y), hi.v3(CURB_H), [top, face, face], mt);
    }
}

fn tree(m: &mut Mesh, t: &Tree, rng: &mut Rng) {
    let s = t.scale;
    let base = M4::translate(t.p.v3(0.0));
    let trunk = rgb(96, 72, 52);
    let mt_t = mat(0.95, 0.0, 0.0, kind::PLAIN);
    let mt_f = mat(0.9, 0.0, 0.0, kind::FOLIAGE);
    match t.kind {
        1 => {
            // Conifer.
            m.frustum(&base, 0.16 * s, 0.1 * s, 1.6 * s, 6, trunk, mt_t, false);
            let g = rgb(46, 98, 62);
            for (y, r, h) in [(1.2, 1.5, 2.4), (2.6, 1.15, 2.1), (3.9, 0.8, 1.9)] {
                let col = shade(g, rng.range(0.9, 1.1));
                m.frustum(&M4::translate(t.p.v3(y * s)), r * s, 0.0, h * s, 8, col, mt_f, true);
            }
        }
        2 => {
            // Cherry tree.
            m.frustum(&base, 0.2 * s, 0.13 * s, 2.0 * s, 6, rgb(84, 62, 56), mt_t, false);
            let g = rgb(244, 184, 204);
            for _ in 0..4 {
                let o = v3(rng.range(-0.9, 0.9), rng.range(2.5, 3.6), rng.range(-0.9, 0.9)) * s;
                let r = rng.range(1.0, 1.5) * s;
                let col = shade(g, rng.range(0.92, 1.06));
                m.ellipsoid(&M4::translate(t.p.v3(0.0) + o), v3(r, r * 0.8, r), 8, 5, col, mt_f);
            }
        }
        _ => {
            m.frustum(&base, 0.22 * s, 0.14 * s, 2.3 * s, 6, trunk, mt_t, false);
            let g = rgb(72, 128, 62);
            for _ in 0..3 {
                let o = v3(rng.range(-0.7, 0.7), rng.range(2.9, 4.2), rng.range(-0.7, 0.7)) * s;
                let r = rng.range(1.3, 1.9) * s;
                let col = shade(g, rng.range(0.85, 1.12));
                m.ellipsoid(&M4::translate(t.p.v3(0.0) + o), v3(r, r * 0.85, r), 8, 5, col, mt_f);
            }
        }
    }
}

/// The simple stand-in for one kind of tree, standing at the origin on y = 0. The game draws
/// it once per tree, placed, turned and scaled, until the detailed model of the kind is there.
pub fn tree_mesh(kind: u8) -> Mesh {
    let mut m = Mesh::new();
    let mut rng = Rng(0x51ed_270b ^ (kind as u32 * 0x9e37_79b9));
    tree(&mut m, &Tree { p: v2(0.0, 0.0), scale: 1.0, kind }, &mut rng);
    m
}

/// Pole with a yaw-rotated frame at `p`: local +z faces `yaw + 180deg` (towards viewers the
/// sign faces), i.e. the sign front normal is the forward vector of `yaw`.
fn frame_at(p: V2, y: f32, yaw: f32) -> M4 {
    M4::from_rt(Quat::from_yaw(yaw), p.v3(y))
}

fn sign_post(m: &mut Mesh, s: &Sign) {
    let grey = rgb(150, 152, 156);
    let mt = mat(0.5, 0.6, 0.0, kind::PLAIN);
    // Local frame: -Z is the facing direction (front of the sign).
    let f = frame_at(s.p, 0.0, s.yaw);
    match s.style {
        0 => {
            m.frustum(&M4::translate(s.p.v3(GRASS_Y)), 0.04, 0.04, 2.75, 6, grey, mt, true);
            let (h, y) = (0.42, 2.3);
            let p = [
                f.point(v3(h, y - h, -0.06)),
                f.point(v3(-h, y - h, -0.06)),
                f.point(v3(-h, y + h, -0.06)),
                f.point(v3(h, y + h, -0.06)),
            ];
            atlas_quad(m, p, s.cell, 0.6);
        }
        1 => {
            for x in [-1.2f32, 1.2] {
                m.frustum(&M4::translate(f.point(v3(x, GRASS_Y, 0.0))), 0.05, 0.05, 2.2, 6, grey, mt, true);
            }
            let (hw, y0, y1) = (1.6, 1.3, 2.1);
            m.boxm(&f.mul(&M4::translate(v3(0.0, (y0 + y1) * 0.5, 0.0))), v3(hw + 0.05, (y1 - y0) * 0.5 + 0.05, 0.03), rgb(40, 96, 70), mat(0.7, 0.0, 0.0, kind::PLAIN));
            let p = [
                f.point(v3(hw, y0, -0.045)),
                f.point(v3(-hw, y0, -0.045)),
                f.point(v3(-hw, y1, -0.045)),
                f.point(v3(hw, y1, -0.045)),
            ];
            atlas_quad(m, p, s.cell, 0.6);
        }
        _ => {
            // Road paint: readable by a driver travelling along `yaw`.
            let fw = V2::from_yaw(s.yaw);
            let l = fw.left();
            let (hw, hl) = (1.15, 1.7);
            let y = LINE_Y + 0.002;
            let p = [
                (s.p - fw * hl + l * hw).v3(y),
                (s.p - fw * hl - l * hw).v3(y),
                (s.p + fw * hl - l * hw).v3(y),
                (s.p + fw * hl + l * hw).v3(y),
            ];
            atlas_quad(m, p, s.cell, 0.8);
        }
    }
}

fn signal(m: &mut Mesh, s: &Signal) {
    let grey = rgb(120, 124, 128);
    let mt = mat(0.5, 0.5, 0.0, kind::PLAIN);
    let h = 5.6;
    m.frustum(&M4::translate(s.pole.v3(GRASS_Y)), 0.11, 0.09, h + 0.3, 8, grey, mt, true);
    // Horizontal arm from the pole to the head.
    let d = s.head - s.pole;
    let len = d.len();
    if len > 0.1 {
        let dir = d.norm();
        let x = v3(dir.x, 0.0, dir.z);
        // The frustum runs along local +Y, mapped here to the arm direction.
        let arm = M4::from_basis(V3::UP.cross(x), x, -V3::UP, s.pole.v3(h));
        m.frustum(&arm, 0.06, 0.05, len, 6, grey, mt, false);
    }
    // Head: horizontal housing with green, yellow, red from the viewer's left to right.
    let f = frame_at(s.head, h, s.yaw);
    let housing = rgb(58, 62, 66);
    m.boxm(&f, v3(0.68, 0.24, 0.13), housing, mat(0.6, 0.2, 0.0, kind::PLAIN));
    // Visor shades.
    let base = (s.group as u32) * 3;
    // Seen from the front (viewer looks along +local z towards the sign whose front is -z),
    // the viewer's left is local +x.
    let lamps = [(0.44f32, 2u32, rgb(40, 230, 170)), (0.0, 1, rgb(255, 196, 40)), (-0.44, 0, rgb(255, 56, 48))];
    for (x, ch, col) in lamps {
        let lm = f.mul(&M4::from_rt(Quat::axis_angle(v3(1.0, 0.0, 0.0), -90.0 * DEG), v3(x, 0.0, -0.135)));
        m.disc(&lm, 0.16, 0.0, 12, col, mat(0.4, 0.0, 1.0, kind::LAMP0 + base + ch));
        m.boxm(&f.mul(&M4::translate(v3(x, 0.19, -0.24))), v3(0.19, 0.012, 0.12), housing, mat(0.6, 0.2, 0.0, kind::PLAIN));
    }
}

fn street_lamp(m: &mut Mesh, p: V2, yaw: f32) {
    let grey = rgb(132, 136, 140);
    let mt = mat(0.45, 0.6, 0.0, kind::PLAIN);
    m.frustum(&M4::translate(p.v3(GRASS_Y)), 0.09, 0.06, 6.2, 6, grey, mt, false);
    let f = frame_at(p, 6.1, yaw);
    m.boxm(&f.mul(&M4::translate(v3(0.0, 0.05, -0.7))), v3(0.05, 0.04, 0.75), grey, mt);
    m.boxm(&f.mul(&M4::translate(v3(0.0, 0.0, -1.45))), v3(0.16, 0.06, 0.34), rgb(90, 94, 98), mt);
    m.boxm(&f.mul(&M4::translate(v3(0.0, -0.07, -1.45))), v3(0.12, 0.012, 0.28), rgb(255, 244, 214), mat(0.4, 0.0, 1.0, kind::NIGHTLAMP));
}

fn building(m: &mut Mesh, c: V2, half: V2, h: f32, style: u8) {
    let wall = match style {
        0 => rgb(232, 226, 212),
        1 => rgb(206, 214, 220),
        _ => rgb(222, 208, 190),
    };
    let mt = mat(0.85, 0.0, 0.0, kind::CONCRETE);
    let (x0, x1, z0, z1) = (c.x - half.x, c.x + half.x, c.z - half.z, c.z + half.z);
    m.box_mm3(v3(x0, GRASS_Y, z0), v3(x1, h, z1), [rgb(120, 124, 130), wall, wall], mt);
    // Parapet / roof band.
    let band = if style == 0 { rgb(44, 132, 92) } else { rgb(96, 104, 116) };
    m.box_mm(v3(x0 - 0.25, h - 0.1, z0 - 0.25), v3(x1 + 0.25, h + 0.55, z1 + 0.25), band, mt);
    m.box_mm(v3(x0 + 0.4, h + 0.3, z0 + 0.4), v3(x1 - 0.4, h + 0.56, z1 - 0.4), rgb(112, 116, 122), mt);
    // Window bands on the long facades (north faces the course).
    let wmat = mat(0.15, 0.0, 0.35, kind::WINDOWS);
    let floors = ((h - 0.8) / 3.0).floor().max(1.0) as i32;
    let glass = rgb(92, 128, 156);
    for fl in 0..floors {
        let y0 = 1.0 + fl as f32 * 3.0;
        let y1 = y0 + 1.5;
        let n = ((half.x * 2.0 - 2.0) / 2.6).floor() as i32;
        for i in 0..n {
            let wx0 = x0 + 1.3 + i as f32 * ((half.x * 2.0 - 2.6) / n as f32);
            let wx1 = wx0 + 1.7;
            if style == 0 && fl == 0 && (wx0 + wx1) * 0.5 > c.x - 3.2 && (wx0 + wx1) * 0.5 < c.x + 3.2 {
                continue; // entrance
            }
            // North face (normal -z): counter-clockwise seen from the north.
            m.quad(v3(wx1, y0, z0 - 0.03), v3(wx0, y0, z0 - 0.03), v3(wx0, y1, z0 - 0.03), v3(wx1, y1, z0 - 0.03), glass, wmat);
            m.quad(v3(wx0, y0, z1 + 0.03), v3(wx1, y0, z1 + 0.03), v3(wx1, y1, z1 + 0.03), v3(wx0, y1, z1 + 0.03), glass, wmat);
        }
        let nz = ((half.z * 2.0 - 2.0) / 2.6).floor() as i32;
        for i in 0..nz {
            let wz0 = z0 + 1.3 + i as f32 * ((half.z * 2.0 - 2.6) / nz.max(1) as f32);
            let wz1 = wz0 + 1.7;
            m.quad(v3(x0 - 0.03, y0, wz0), v3(x0 - 0.03, y0, wz1), v3(x0 - 0.03, y1, wz1), v3(x0 - 0.03, y1, wz0), glass, wmat);
            m.quad(v3(x1 + 0.03, y0, wz1), v3(x1 + 0.03, y0, wz0), v3(x1 + 0.03, y1, wz0), v3(x1 + 0.03, y1, wz1), glass, wmat);
        }
    }
    if style == 0 {
        // Entrance: glass doors, canopy and the school name board on the north face.
        m.quad(v3(c.x + 2.2, 0.15, z0 - 0.04), v3(c.x - 2.2, 0.15, z0 - 0.04), v3(c.x - 2.2, 2.6, z0 - 0.04), v3(c.x + 2.2, 2.6, z0 - 0.04), rgb(70, 104, 128), wmat);
        m.box_mm(v3(c.x - 3.6, 2.85, z0 - 2.6), v3(c.x + 3.6, 3.1, z0), rgb(44, 132, 92), mt);
        for x in [-3.3f32, 3.3] {
            m.frustum(&M4::translate(v3(c.x + x, SIDEWALK_H, z0 - 2.3)), 0.09, 0.09, 2.75, 8, rgb(210, 210, 206), mt, false);
        }
        let (bw, by0, by1) = (9.0, h - 2.0, h - 0.4);
        let p = [
            v3(c.x + bw, by0, z0 - 0.08),
            v3(c.x - bw, by0, z0 - 0.08),
            v3(c.x - bw, by1, z0 - 0.08),
            v3(c.x + bw, by1, z0 - 0.08),
        ];
        m.box_mm(v3(c.x - bw - 0.15, by0 - 0.15, z0 - 0.07), v3(c.x + bw + 0.15, by1 + 0.15, z0), rgb(250, 250, 246), mt);
        atlas_quad(m, p, 14, 0.6);
    } else if style == 2 {
        // Garage doors on the north face.
        for i in 0..4 {
            let gx = x0 + 2.5 + i as f32 * 8.2;
            m.quad(v3(gx + 5.6, 0.0, z0 - 0.04), v3(gx, 0.0, z0 - 0.04), v3(gx, 4.4, z0 - 0.04), v3(gx + 5.6, 4.4, z0 - 0.04), rgb(150, 156, 162), mat(0.5, 0.5, 0.0, kind::PLAIN));
        }
    }
}

const WALLS: [u32; 6] = [rgb(236, 232, 222), rgb(214, 204, 186), rgb(198, 202, 206), rgb(178, 164, 146), rgb(226, 218, 196), rgb(160, 156, 150)];
const ROOFS: [u32; 6] = [rgb(56, 60, 68), rgb(96, 62, 52), rgb(62, 80, 104), rgb(118, 70, 54), rgb(78, 78, 82), rgb(70, 92, 84)];
const AWNINGS: [u32; 6] = [rgb(196, 58, 48), rgb(40, 108, 168), rgb(58, 138, 78), rgb(228, 156, 40), rgb(132, 60, 120), rgb(60, 60, 64)];

/// Window quad on a wall of the frame `f`: the wall plane is local z = `z` facing `-z` when
/// `front`, else `+z`; x and y give the opening.
fn window(m: &mut Mesh, f: &M4, x0: f32, x1: f32, y0: f32, y1: f32, z: f32, front: bool) {
    let wm = mat(0.15, 0.0, 0.35, kind::WINDOWS);
    let glass = rgb(88, 116, 140);
    let frame = rgb(70, 72, 76);
    let mt = mat(0.6, 0.3, 0.0, kind::PLAIN);
    let (o, s) = if front { (-0.03, -1.0) } else { (0.03, 1.0) };
    let p = |x: f32, y: f32, dz: f32| f.point(v3(x, y, z + o + dz * s));
    if front {
        m.quad(p(x1, y0, 0.0), p(x0, y0, 0.0), p(x0, y1, 0.0), p(x1, y1, 0.0), glass, wm);
    } else {
        m.quad(p(x0, y0, 0.0), p(x1, y0, 0.0), p(x1, y1, 0.0), p(x0, y1, 0.0), glass, wm);
    }
    // Sill.
    let c = f.point(v3((x0 + x1) * 0.5, y0 - 0.04, z + s * 0.06));
    let q = Quat::from_yaw(f.dir(v3(0.0, 0.0, -1.0)).xz().yaw());
    m.boxm(&M4::from_rt(q, c), v3((x1 - x0) * 0.5 + 0.06, 0.04, 0.07), frame, mt);
}

/// Windows along a wall at local z (front or back), centred, per floor.
fn window_rows(m: &mut Mesh, f: &M4, w: f32, z: f32, front: bool, floors: i32, fh: f32, pitch: f32, ww: f32, wh: f32, skip_door: bool) {
    let n = ((w - 1.6) / pitch).floor().max(1.0) as i32;
    let span = n as f32 * pitch;
    for fl in 0..floors {
        let y0 = 0.9 + fl as f32 * fh;
        for i in 0..n {
            let x = -span * 0.5 + (i as f32 + 0.5) * pitch;
            if skip_door && fl == 0 && i == 0 {
                continue;
            }
            window(m, f, x - ww * 0.5, x + ww * 0.5, y0, y0 + wh, z, front);
        }
    }
}

/// Gable roof over a w x d plan at eave height h, ridge along local x.
fn gable(m: &mut Mesh, f: &M4, w: f32, d: f32, h: f32, rise: f32, wall: u32, roof: u32) {
    let o = 0.45;
    let (hx, hz) = (w * 0.5 + o, d * 0.5 + o);
    let p = |x: f32, y: f32, z: f32| f.point(v3(x, y, z));
    let mr = mat(0.7, 0.1, 0.0, kind::PLAIN);
    let ye = h - o * rise / (d * 0.5);
    let top = h + rise;
    // Slopes, front (-z) and back.
    m.quad(p(hx, ye, -hz), p(-hx, ye, -hz), p(-hx, top, 0.0), p(hx, top, 0.0), roof, mr);
    m.quad(p(-hx, ye, hz), p(hx, ye, hz), p(hx, top, 0.0), p(-hx, top, 0.0), roof, mr);
    // Undersides so the overhang is not see-through from below.
    m.quad(p(-hx, ye, -hz), p(hx, ye, -hz), p(hx, top - 0.02, 0.0), p(-hx, top - 0.02, 0.0), shade(roof, 0.6), mr);
    m.quad(p(hx, ye, hz), p(-hx, ye, hz), p(-hx, top - 0.02, 0.0), p(hx, top - 0.02, 0.0), shade(roof, 0.6), mr);
    // Gable ends.
    let mw = mat(0.85, 0.0, 0.0, kind::CONCRETE);
    let (gx, gz) = (w * 0.5, d * 0.5);
    m.tri(p(gx, h, -gz), p(gx, top - rise * o / (d * 0.5 + o) * 0.0, 0.0), p(gx, h, gz), wall, mw);
    m.tri(p(-gx, h, gz), p(-gx, top, 0.0), p(-gx, h, -gz), wall, mw);
}

fn town_house(m: &mut Mesh, h: &House) {
    let f = M4::from_rt(Quat::from_yaw(h.yaw), h.c.v3(GRASS_Y));
    let (w, d) = (h.w, h.d);
    let tone = h.tone as usize % 6;
    let mw = mat(0.85, 0.0, 0.0, kind::CONCRETE);
    let mt = mat(0.6, 0.2, 0.0, kind::PLAIN);
    let wall = WALLS[tone];
    match h.kind {
        Kind::House | Kind::Farm => {
            let farm = h.kind == Kind::Farm;
            let wall = if farm { [rgb(214, 206, 188), rgb(120, 96, 72), rgb(230, 226, 214)][tone % 3] } else { wall };
            m.boxm(&f.mul(&M4::translate(v3(0.0, h.h * 0.5, 0.0))), v3(w * 0.5, h.h * 0.5, d * 0.5), wall, mw);
            // Foundation band.
            m.boxm(&f.mul(&M4::translate(v3(0.0, 0.2, 0.0))), v3(w * 0.5 + 0.04, 0.24, d * 0.5 + 0.04), rgb(150, 150, 146), mw);
            let roof = if farm { [rgb(70, 74, 82), rgb(52, 56, 64), rgb(110, 66, 50)][tone % 3] } else { ROOFS[(tone + h.c.x.abs() as usize) % 6] };
            gable(m, &f, w, d, h.h, d * 0.3, wall, roof);
            let floors = if h.h > 4.5 { 2 } else { 1 };
            window_rows(m, &f, w, -d * 0.5, true, floors, 2.7, 2.6, 1.5, 1.2, true);
            window_rows(m, &f, w, d * 0.5, false, floors, 2.7, 3.2, 1.4, 1.0, false);
            // Front door and its canopy.
            let dx = -(((w - 1.6) / 2.6).floor().max(1.0) * 2.6) * 0.5 + 1.3;
            let door = [f.point(v3(dx + 0.5, 0.2, -d * 0.5 - 0.03)), f.point(v3(dx - 0.5, 0.2, -d * 0.5 - 0.03)), f.point(v3(dx - 0.5, 2.2, -d * 0.5 - 0.03)), f.point(v3(dx + 0.5, 2.2, -d * 0.5 - 0.03))];
            m.quad(door[0], door[1], door[2], door[3], rgb(92, 70, 54), mat(0.6, 0.0, 0.0, kind::PLAIN));
            m.boxm(&f.mul(&M4::translate(v3(dx, 2.45, -d * 0.5 - 0.45))), v3(0.8, 0.05, 0.45), rgb(90, 92, 96), mt);
            if !farm && h.h > 4.5 && tone % 2 == 0 {
                // Balcony on the upper floor.
                let y = 2.85;
                m.boxm(&f.mul(&M4::translate(v3(w * 0.15, y, -d * 0.5 - 0.6))), v3(w * 0.3, 0.08, 0.6), rgb(200, 198, 192), mw);
                m.boxm(&f.mul(&M4::translate(v3(w * 0.15, y + 0.55, -d * 0.5 - 1.17))), v3(w * 0.3, 0.5, 0.03), rgb(180, 182, 186), mt);
            }
            // Block wall along the front of the plot, open at the drive and the door.
            let zf = -d * 0.5 - 2.4;
            let block = rgb(176, 174, 168);
            for (a, b) in [(-w * 0.5 - 0.6, dx - 0.9), (dx + 0.9, w * 0.5 - 3.0)] {
                if b - a > 0.4 {
                    m.boxm(&f.mul(&M4::translate(v3((a + b) * 0.5, 0.55, zf))), v3((b - a) * 0.5, 0.6, 0.08), block, mw);
                }
            }
        }
        Kind::Shed => {
            m.boxm(&f.mul(&M4::translate(v3(0.0, h.h * 0.5, 0.0))), v3(w * 0.5, h.h * 0.5, d * 0.5), rgb(124, 112, 98), mt);
            gable(m, &f, w, d, h.h, 0.9, rgb(124, 112, 98), rgb(150, 154, 158));
            let p = |x: f32, y: f32| f.point(v3(x, y, -d * 0.5 - 0.03));
            m.quad(p(2.0, 0.0), p(-2.0, 0.0), p(-2.0, 2.5), p(2.0, 2.5), rgb(60, 58, 56), mt);
        }
        Kind::Flats => {
            let floors = (h.h / 3.0).round() as i32;
            m.boxm(&f.mul(&M4::translate(v3(0.0, h.h * 0.5, 0.0))), v3(w * 0.5, h.h * 0.5, d * 0.5), wall, mw);
            m.boxm(&f.mul(&M4::translate(v3(0.0, h.h + 0.35, 0.0))), v3(w * 0.5 + 0.1, 0.35, d * 0.5 + 0.1), shade(wall, 0.85), mw);
            window_rows(m, &f, w, d * 0.5, false, floors, 3.0, 3.0, 1.6, 1.3, false);
            window_rows(m, &f, w, -d * 0.5, true, floors, 3.0, 3.6, 2.2, 1.9, false);
            // Balconies along the front, a slab and a rail per floor.
            for fl in 1..floors {
                let y = fl as f32 * 3.0;
                m.boxm(&f.mul(&M4::translate(v3(0.0, y, -d * 0.5 - 0.7))), v3(w * 0.5, 0.1, 0.7), rgb(206, 204, 198), mw);
                m.boxm(&f.mul(&M4::translate(v3(0.0, y + 0.6, -d * 0.5 - 1.38))), v3(w * 0.5, 0.5, 0.04), shade(wall, 0.92), mw);
            }
            // Stair core on one end.
            m.boxm(&f.mul(&M4::translate(v3(w * 0.5 + 1.2, h.h * 0.5, 0.0))), v3(1.2, h.h * 0.5, 2.0), shade(wall, 0.9), mw);
        }
        Kind::Shop => {
            m.boxm(&f.mul(&M4::translate(v3(0.0, h.h * 0.5, 0.0))), v3(w * 0.5, h.h * 0.5, d * 0.5), wall, mw);
            m.boxm(&f.mul(&M4::translate(v3(0.0, h.h + 0.3, -0.2))), v3(w * 0.5, 0.3, d * 0.5 + 0.2), shade(wall, 0.8), mw);
            // Shop front: glass, an awning and a sign band above it.
            window(m, &f, -w * 0.5 + 0.4, w * 0.5 - 0.4, 0.1, 2.5, -d * 0.5, true);
            let aw = AWNINGS[(tone + h.c.z.abs() as usize) % 6];
            let p = |x: f32, y: f32, z: f32| f.point(v3(x, y, z));
            let z0 = -d * 0.5;
            m.quad(p(w * 0.5 - 0.2, 2.6, z0 - 1.3), p(-w * 0.5 + 0.2, 2.6, z0 - 1.3), p(-w * 0.5 + 0.2, 3.1, z0), p(w * 0.5 - 0.2, 3.1, z0), aw, mat(0.8, 0.0, 0.0, kind::PLAIN));
            m.quad(p(-w * 0.5 + 0.2, 2.6, z0 - 1.3), p(w * 0.5 - 0.2, 2.6, z0 - 1.3), p(w * 0.5 - 0.2, 3.08, z0), p(-w * 0.5 + 0.2, 3.08, z0), shade(aw, 0.5), mat(0.8, 0.0, 0.0, kind::PLAIN));
            m.boxm(&f.mul(&M4::translate(v3(0.0, 3.55, z0 - 0.08))), v3(w * 0.5 - 0.6, 0.35, 0.06), rgb(244, 240, 228), mat(0.5, 0.0, 0.4, kind::NIGHTLAMP));
            let floors = (h.h / 3.2).round() as i32;
            if floors > 1 {
                for fl in 1..floors {
                    let y0 = fl as f32 * 3.2 + 0.9;
                    let n = ((w - 1.6) / 2.8).floor().max(1.0) as i32;
                    for i in 0..n {
                        let x = -(n as f32 * 2.8) * 0.5 + (i as f32 + 0.5) * 2.8;
                        window(m, &f, x - 0.8, x + 0.8, y0, y0 + 1.3, z0, true);
                    }
                }
            }
        }
        Kind::Store => {
            // Convenience store: a white box with a glass front and coloured bands (no brand).
            m.boxm(&f.mul(&M4::translate(v3(0.0, h.h * 0.5, 0.0))), v3(w * 0.5, h.h * 0.5, d * 0.5), rgb(244, 244, 240), mw);
            let z0 = -d * 0.5;
            window(m, &f, -w * 0.5 + 0.6, w * 0.5 - 4.0, 0.05, 2.7, z0, true);
            let p = |x: f32, y: f32| f.point(v3(x, y, z0 - 0.03));
            m.quad(p(w * 0.5 - 1.2, 0.0), p(w * 0.5 - 3.2, 0.0), p(w * 0.5 - 3.2, 2.5), p(w * 0.5 - 1.2, 2.5), rgb(80, 110, 132), mat(0.15, 0.0, 0.35, kind::WINDOWS));
            for (y, col) in [(3.05f32, rgb(40, 150, 90)), (3.45, rgb(250, 150, 40)), (3.85, rgb(40, 110, 190))] {
                m.boxm(&f.mul(&M4::translate(v3(0.0, y, z0 - 0.06))), v3(w * 0.5 + 0.02, 0.18, 0.06), col, mat(0.5, 0.0, 0.5, kind::NIGHTLAMP));
            }
            m.boxm(&f.mul(&M4::translate(v3(0.0, 2.85, z0 - 0.9))), v3(w * 0.5, 0.06, 0.9), rgb(230, 230, 226), mw);
            // Pole sign by the street.
            let ps = f.mul(&M4::translate(v3(-w * 0.5 + 0.5, 0.0, z0 - 13.2)));
            m.frustum(&ps, 0.14, 0.12, 6.0, 8, rgb(150, 152, 156), mat(0.5, 0.6, 0.0, kind::PLAIN), false);
            m.boxm(&ps.mul(&M4::translate(v3(0.0, 6.4, 0.0))), v3(1.1, 0.8, 0.2), rgb(248, 248, 244), mat(0.4, 0.0, 0.6, kind::NIGHTLAMP));
            for (y, col) in [(6.0f32, rgb(40, 150, 90)), (6.4, rgb(250, 150, 40)), (6.8, rgb(40, 110, 190))] {
                m.boxm(&ps.mul(&M4::translate(v3(0.0, y, 0.0))), v3(1.12, 0.12, 0.22), col, mat(0.4, 0.0, 0.6, kind::NIGHTLAMP));
            }
        }
    }
}

/// A sagging wire between two points as a few thin boxes.
fn wire(m: &mut Mesh, a: V3, b: V3, sag: f32) {
    let n = 4;
    let col = rgb(34, 34, 36);
    let mt = mat(0.5, 0.4, 0.0, kind::PLAIN);
    let at = |t: f32| a.lerp(b, t) - v3(0.0, sag * 4.0 * t * (1.0 - t), 0.0);
    for k in 0..n {
        let (p, q) = (at(k as f32 / n as f32), at((k + 1) as f32 / n as f32));
        let d = q - p;
        let len = d.len();
        let y = d.norm();
        let x = y.cross(V3::UP).norm();
        let z = x.cross(y);
        let f = M4::from_basis(x, y, z, p);
        m.frustum(&f, 0.012, 0.012, len, 3, col, mt, false);
    }
}

fn town(m: &mut Mesh, c: &Course) {
    let t = &c.town;
    for h in &t.houses {
        town_house(m, h);
    }
    // Paddies: flooded fields inside low earth banks.
    let water = rgb(92, 118, 96);
    let bank = rgb(112, 132, 74);
    for p in &t.paddies {
        flat_patch(m, *p, -0.015, 30.0, water, mat(0.12, 0.0, 0.0, kind::PLAIN));
        for k in 0..4 {
            let (a, b) = (p[k], p[(k + 1) % 4]);
            let lo = v2(a.x.min(b.x) - 0.35, a.z.min(b.z) - 0.35);
            let hi = v2(a.x.max(b.x) + 0.35, a.z.max(b.z) + 0.35);
            m.box_mm(lo.v3(GRASS_Y), hi.v3(0.12), bank, mat(1.0, 0.0, 0.0, kind::GRASS));
        }
    }
    // Driveways and the car park's lines.
    for (a, b, hw) in &t.drives {
        let d = *b - *a;
        let len = d.len();
        if len > 0.5 {
            m.ground_quad((*a + *b) * 0.5, d * (1.0 / len), *hw, len * 0.5, 0.004, rgb(170, 168, 162), mat(0.9, 0.0, 0.0, kind::CONCRETE));
        }
    }
    for (p, d, hl) in &t.lines {
        m.ground_quad(*p, *d, 0.06, *hl, LINE_Y, WHITE, mat(0.75, 0.0, 0.0, kind::PAINTLINE));
    }
    // Utility poles: concrete, a cross-arm, a transformer on some, a lamp facing the road.
    let conc = rgb(170, 168, 160);
    let mc = mat(0.8, 0.0, 0.0, kind::CONCRETE);
    let tops: Vec<(V3, V3)> = t
        .poles
        .iter()
        .enumerate()
        .map(|(i, p)| {
            // Cross-arm across the line of the poles.
            let next = t.wires.iter().find(|w| w.0 == i || w.1 == i).map(|w| if w.0 == i { t.poles[w.1] } else { t.poles[w.0] });
            let along = next.map(|q| (q - *p).norm()).unwrap_or(v2(1.0, 0.0));
            (p.v3(8.6), along.left().v3(0.0))
        })
        .collect();
    for (i, p) in t.poles.iter().enumerate() {
        m.frustum(&M4::translate(p.v3(GRASS_Y)), 0.17, 0.11, 9.2, 8, conc, mc, true);
        let (top, across) = tops[i];
        let q = Quat::from_yaw(across.xz().yaw());
        m.boxm(&M4::from_rt(q, top), v3(0.05, 0.05, 0.75), rgb(110, 112, 116), mat(0.5, 0.6, 0.0, kind::PLAIN));
        if i % 4 == 1 {
            m.frustum(&M4::translate(p.v3(6.2) + across * 0.32), 0.24, 0.24, 0.9, 8, rgb(150, 154, 152), mat(0.5, 0.3, 0.0, kind::PLAIN), true);
        }
        if i % 2 == 0 {
            let lamp = top - v3(0.0, 2.6, 0.0) + across * 0.0;
            m.boxm(&M4::translate(lamp), v3(0.12, 0.06, 0.12), rgb(255, 240, 210), mat(0.4, 0.0, 1.0, kind::NIGHTLAMP));
        }
    }
    for (a, b) in &t.wires {
        let (ta, xa) = tops[*a];
        let (tb, xb) = tops[*b];
        for k in [-0.6f32, 0.0, 0.6] {
            let pa = ta + xa * k + v3(0.0, 0.08, 0.0);
            let pb = tb + xb * k + v3(0.0, 0.08, 0.0);
            wire(m, pa, pb, 0.35);
        }
        wire(m, ta - v3(0.0, 1.4, 0.0), tb - v3(0.0, 1.4, 0.0), 0.25);
    }
}

fn fence(m: &mut Mesh) {
    let green = rgb(58, 122, 96);
    let mt = mat(0.6, 0.4, 0.0, kind::PLAIN);
    let (x0, x1, z0, z1) = (LOT_X0, LOT_X1, LOT_Z0, LOT_Z1);
    let h = 1.5;
    let mut side = |a: V2, b: V2| {
        let len = a.dist(b);
        let n = (len / 3.0).round() as i32;
        for i in 0..=n {
            let p = a + (b - a) * (i as f32 / n as f32);
            m.box_mm(v3(p.x - 0.04, GRASS_Y, p.z - 0.04), v3(p.x + 0.04, h, p.z + 0.04), green, mt);
        }
        let lo = v2(a.x.min(b.x) - 0.02, a.z.min(b.z) - 0.02);
        let hi = v2(a.x.max(b.x) + 0.02, a.z.max(b.z) + 0.02);
        for y in [0.25f32, 0.65, 1.05, 1.42] {
            m.box_mm(lo.v3(y - 0.022), hi.v3(y + 0.022), green, mt);
        }
    };
    side(v2(x0, z0), v2(x1, z0));
    side(v2(x1, z0), v2(x1, GATE_Z - GATE_HALF));
    side(v2(x1, GATE_Z + GATE_HALF), v2(x1, z1));
    side(v2(x1, z1), v2(x0, z1));
    side(v2(x0, z1), v2(x0, z0));
    // Gate pillars with the school's name plate facing the street.
    for sz in [-1.0f32, 1.0] {
        let z = GATE_Z + sz * (GATE_HALF + 0.3);
        m.box_mm(v3(x1 - 0.3, GRASS_Y, z - 0.3), v3(x1 + 0.3, 2.2, z + 0.3), rgb(214, 208, 196), mat(0.85, 0.0, 0.0, kind::CONCRETE));
        m.box_mm(v3(x1 - 0.36, 2.2, z - 0.36), v3(x1 + 0.36, 2.32, z + 0.36), rgb(170, 166, 158), mat(0.85, 0.0, 0.0, kind::CONCRETE));
    }
    let (zb, xb) = (GATE_Z + GATE_HALF + 0.3, x1 + 0.31);
    atlas_quad(m, [v3(xb, 1.2, zb + 0.28), v3(xb, 1.2, zb - 0.28), v3(xb, 1.9, zb - 0.28), v3(xb, 1.9, zb + 0.28)], 14, 0.6);
}

fn level_crossing(m: &mut Mesh, c: &Course) {
    let (cx, cz) = (R4_X, XING_Z);
    let half = 16.0;
    let steel = rgb(120, 112, 104);
    let mt_s = mat(0.35, 0.9, 0.0, kind::PLAIN);
    let gauge = 1.067 * 0.5;
    // Ballast bed and sleepers outside the road.
    let bed = rgb(128, 118, 106);
    let mt_b = mat(1.0, 0.0, 0.0, kind::CONCRETE);
    for side in [-1.0f32, 1.0] {
        let xa = cx + side * (HW_SUB + 0.02);
        let xb = cx + side * half;
        let (lo, hi) = (xa.min(xb), xa.max(xb));
        m.box_mm3(v3(lo, GRASS_Y, cz - 1.5), v3(hi, 0.06, cz + 1.5), [bed, shade(bed, 0.85), bed], mt_b);
        let mut x = lo + 0.3;
        while x < hi - 0.2 {
            m.box_mm(v3(x - 0.11, 0.06, cz - 1.0), v3(x + 0.11, 0.13, cz + 1.0), rgb(96, 82, 70), mt_b);
            x += 0.62;
        }
        // Buffer stop.
        let bx = cx + side * (half - 0.4);
        m.box_mm(v3(bx - 0.15, 0.06, cz - 0.9), v3(bx + 0.15, 1.0, cz + 0.9), rgb(210, 60, 50), mt_b);
    }
    // Rails (flush with the road inside the crossing).
    for g in [-gauge, gauge] {
        m.box_mm(v3(cx - half + 0.5, 0.0, cz + g - 0.035), v3(cx + half - 0.5, 0.2, cz + g + 0.035), steel, mt_s);
    }
    // Rubber panels in the road.
    m.box_mm3(v3(cx - HW_SUB, -0.02, cz - 1.5), v3(cx + HW_SUB, 0.012, cz + 1.5), [rgb(52, 52, 56), rgb(52, 52, 56), rgb(52, 52, 56)], mat(0.9, 0.0, 0.0, kind::PLAIN));
    for g in [-gauge, gauge] {
        m.box_mm(v3(cx - HW_SUB, 0.0, cz + g - 0.035), v3(cx + HW_SUB, 0.022, cz + g + 0.035), steel, mt_s);
    }
    // Warning posts with crossbuck and two alternating lamps.
    for (p, yaw) in &c.xing_posts {
        let f = frame_at(*p, 0.0, *yaw);
        let yel = rgb(248, 200, 30);
        let mt = mat(0.6, 0.2, 0.0, kind::PLAIN);
        for k in 0..6 {
            let col = if k % 2 == 0 { yel } else { rgb(30, 30, 30) };
            m.frustum(&M4::translate(p.v3(GRASS_Y + k as f32 * 0.55)), 0.07, 0.07, 0.55, 8, col, mt, k == 5);
        }
        let (hh, y) = (0.6, 3.0);
        let q = [f.point(v3(hh, y - hh, -0.09)), f.point(v3(-hh, y - hh, -0.09)), f.point(v3(-hh, y + hh, -0.09)), f.point(v3(hh, y + hh, -0.09))];
        atlas_quad(m, q, 7, 0.6);
        m.boxm(&f.mul(&M4::translate(v3(0.0, 2.15, -0.05))), v3(0.62, 0.2, 0.06), rgb(36, 36, 40), mt);
        for (x, ch) in [(-0.36f32, 6u32), (0.36, 7)] {
            let lm = f.mul(&M4::from_rt(Quat::axis_angle(v3(1.0, 0.0, 0.0), -90.0 * DEG), v3(x, 2.15, -0.115)));
            m.disc(&lm, 0.15, 0.0, 12, rgb(255, 50, 44), mat(0.4, 0.0, 1.0, kind::LAMP0 + ch));
        }
    }
}

/// Flat patch split into cells no larger than `cell`, so that no triangle spans a huge
/// depth range (large triangles lose depth precision when clipped by the near plane).
fn flat_patch(m: &mut Mesh, cs: [V2; 4], y: f32, cell: f32, col: u32, mt: u32) {
    let nu = (cs[0].dist(cs[1]).max(cs[3].dist(cs[2])) / cell).ceil().max(1.0) as usize;
    let nv = (cs[0].dist(cs[3]).max(cs[1].dist(cs[2])) / cell).ceil().max(1.0) as usize;
    let base = m.v.len() as u32;
    for j in 0..=nv {
        let t = j as f32 / nv as f32;
        let (a, b) = (cs[0] + (cs[3] - cs[0]) * t, cs[1] + (cs[2] - cs[1]) * t);
        for i in 0..=nu {
            let p = a + (b - a) * (i as f32 / nu as f32);
            m.vert(p.v3(y), V3::UP, col, mt);
        }
    }
    let w = (nu + 1) as u32;
    for j in 0..nv as u32 {
        for i in 0..nu as u32 {
            let k = base + j * w + i;
            m.i.extend_from_slice(&[k, k + 1, k + w + 1, k, k + w + 1, k + w]);
        }
    }
}

/// Grass plane: fine cells around the school, coarse ones out to the mountains.
fn ground(m: &mut Mesh, col: u32, mt: u32) {
    let axis = |inner: f32| {
        let mut v = vec![-2400.0f32, -1300.0, -800.0, -520.0, -360.0, -260.0];
        let mut x = -inner;
        while x < inner - 0.01 {
            v.push(x);
            x += 16.0;
        }
        v.extend_from_slice(&[inner, 260.0, 360.0, 520.0, 800.0, 1300.0, 2400.0]);
        v
    };
    let (xs, zs) = (axis(208.0), axis(176.0));
    let base = m.v.len() as u32;
    for z in &zs {
        for x in &xs {
            m.vert(v3(*x, GRASS_Y, *z), V3::UP, col, mt);
        }
    }
    let w = xs.len() as u32;
    for j in 0..zs.len() as u32 - 1 {
        for i in 0..w - 1 {
            let k = base + j * w + i;
            // Counter-clockwise from above (z grows towards the viewer of a north-up map).
            m.i.extend_from_slice(&[k, k + w, k + w + 1, k, k + w + 1, k + 1]);
        }
    }
}

/// Distant hills: a smooth ring-shaped height field with shared vertices.
fn mountains(m: &mut Mesh) {
    let mut rng = Rng(0x1234_abcd);
    let mt = mat(1.0, 0.0, 0.0, kind::PLAIN);
    let n = 120usize;
    let radii = [330.0f32, 380.0, 440.0, 500.0, 570.0, 660.0, 760.0, 870.0, 990.0, 1150.0];
    // Radial profile (relative height) per ring and a few angular waves per ring.
    let profile = [0.0f32, 0.1, 0.24, 0.3, 0.27, 0.48, 0.78, 1.0, 0.9, 0.55];
    let waves: Vec<[f32; 6]> = (0..radii.len()).map(|_| [rng.range(0.0, TAU), rng.range(0.0, TAU), rng.range(0.0, TAU), rng.range(0.0, TAU), rng.range(0.8, 1.2), rng.range(0.8, 1.2)]).collect();
    let height = |i: usize, k: usize| {
        let a = i as f32 / n as f32 * TAU;
        let w = &waves[k];
        let nse = 0.62 + 0.2 * (3.0 * a + w[0]).sin() + 0.13 * (7.0 * a + w[1]).sin() + 0.09 * (13.0 * a + w[2]).sin() + 0.05 * (29.0 * a + w[3]).sin();
        -2.0 + 210.0 * profile[k] * nse.max(0.15)
    };
    let pos = |i: usize, k: usize| {
        let a = (i % n) as f32 / n as f32 * TAU;
        v3(a.cos() * radii[k], height(i % n, k), a.sin() * radii[k])
    };
    let base = m.v.len() as u32;
    let rings = radii.len();
    for k in 0..rings {
        for i in 0..n {
            let p = pos(i, k);
            // Normal from neighbouring grid points.
            let t = pos(i + 1, k) - pos(i + n - 1, k);
            let r = pos(i, (k + 1).min(rings - 1)) - pos(i, k.saturating_sub(1));
            let nrm = t.cross(r).norm();
            let hk = clamp(p.y / 190.0, 0.0, 1.0);
            let far = clamp((radii[k] - 420.0) / 420.0, 0.0, 1.0);
            let mix = |a: f32, b: f32, t: f32| a + (b - a) * t;
            let tone = mix(1.0, 0.86, hk) * rng.range(0.97, 1.03);
            let col = rgb((mix(84.0, 96.0, far) * tone) as u8, (mix(130.0, 122.0, far) * tone) as u8, (mix(82.0, 128.0, far) * tone) as u8);
            m.vert(p, nrm, col, mt);
        }
    }
    let nn = n as u32;
    for k in 0..rings as u32 - 1 {
        for i in 0..nn {
            let j = (i + 1) % nn;
            let (a, b, c, d) = (base + k * nn + i, base + k * nn + j, base + (k + 1) * nn + j, base + (k + 1) * nn + i);
            m.i.extend_from_slice(&[a, b, c, a, c, d]);
        }
    }
}

/// A prop's mesh standing on its base point at the origin. Signs and signals keep their own
/// heading in the mesh; lamps, poles, cones and trees are turned by their placement.
pub fn prop_mesh(c: &Course, look: Look) -> Mesh {
    let mut m = Mesh::new();
    let o = v2(0.0, 0.0);
    let mt = mat(0.6, 0.0, 0.0, kind::PLAIN);
    match look {
        Look::Pole => {
            for k in 0..5 {
                let col = if k % 2 == 0 { rgb(232, 60, 48) } else { rgb(240, 240, 236) };
                m.frustum(&M4::translate(v3(0.0, k as f32 * 0.29, 0.0)), 0.04, 0.04, 0.29, 6, col, mt, k == 4);
            }
        }
        Look::Cone => {
            m.box_mm(v3(-0.19, 0.0, -0.19), v3(0.19, 0.03, 0.19), rgb(40, 40, 44), mt);
            m.frustum(&M4::translate(v3(0.0, 0.03, 0.0)), 0.15, 0.1, 0.28, 10, rgb(236, 84, 36), mt, false);
            m.frustum(&M4::translate(v3(0.0, 0.31, 0.0)), 0.1, 0.07, 0.14, 10, rgb(244, 244, 240), mt, false);
            m.frustum(&M4::translate(v3(0.0, 0.45, 0.0)), 0.07, 0.025, 0.25, 10, rgb(236, 84, 36), mt, true);
        }
        Look::Lamp => street_lamp(&mut m, o, 0.0),
        Look::Sign(k) => {
            let s = c.signs[k as usize];
            sign_post(&mut m, &Sign { p: o, ..s });
        }
        Look::Signal(k) => {
            let s = c.signals[k as usize];
            signal(&mut m, &Signal { pole: o, head: s.head - s.pole, ..s });
        }
        Look::Tree(k) => return tree_mesh(c.trees[k as usize].kind),
    }
    m
}

pub fn build_world(c: &Course) -> Mesh {
    let mut m = Mesh::new();
    let mt_road = mat(0.92, 0.0, 0.0, kind::ASPHALT);
    let mt_grass = mat(1.0, 0.0, 0.0, kind::GRASS);

    // Ground plane.
    ground(&mut m, rgb(104, 152, 78), mt_grass);

    // Roads.
    for road in &c.roads {
        let l = road.offset(road.hw);
        let r = road.offset(-road.hw);
        for i in 0..l.len() - 1 {
            let y = |p: V2| road_y(road, p);
            let n = (r[i].dist(r[i + 1]).max(l[i].dist(l[i + 1])) / 12.0).ceil().max(1.0) as usize;
            for k in 0..n {
                let (t0, t1) = (k as f32 / n as f32, (k + 1) as f32 / n as f32);
                let (r0, r1) = (r[i] + (r[i + 1] - r[i]) * t0, r[i] + (r[i + 1] - r[i]) * t1);
                let (l0, l1) = (l[i] + (l[i + 1] - l[i]) * t0, l[i] + (l[i + 1] - l[i]) * t1);
                m.quad_n(r0.v3(y(r0)), r1.v3(y(r1)), l1.v3(y(l1)), l0.v3(y(l0)), V3::UP, ASPHALT, mt_road);
            }
        }
    }
    // Hill embankment.
    {
        let mut z = HILL_Z0 - 1.0;
        let end = HILL_Z0 + 2.0 * HILL_RAMP + HILL_TOP + 1.0;
        let grass = rgb(100, 146, 76);
        while z < end {
            let z1 = (z + 0.5).min(end);
            for side in [-1.0f32, 1.0] {
                let col = |zz: f32, k: f32| {
                    let h = hill_profile(zz);
                    let x0 = R3_X + side * HW_SUB;
                    let x1 = R3_X + side * (HW_SUB + 0.6);
                    let x2 = R3_X + side * (HW_SUB + 0.6 + h * 1.6 + 0.01);
                    match k as i32 {
                        0 => v3(x0, h, zz),
                        1 => v3(x1, h, zz),
                        _ => v3(x2, GRASS_Y, zz),
                    }
                };
                let (a0, a1, a2) = (col(z, 0.0), col(z, 1.0), col(z, 2.0));
                let (b0, b1, b2) = (col(z1, 0.0), col(z1, 1.0), col(z1, 2.0));
                if side > 0.0 {
                    m.quad(a0, b0, b1, a1, CONCRETE, mat(0.9, 0.0, 0.0, kind::CONCRETE));
                    m.quad(a1, b1, b2, a2, grass, mt_grass);
                } else {
                    m.quad(b0, a0, a1, b1, CONCRETE, mat(0.9, 0.0, 0.0, kind::CONCRETE));
                    m.quad(b1, a1, a2, b2, grass, mt_grass);
                }
            }
            z = z1;
        }
    }
    // Fillets.
    for f in &c.fillets {
        let centre = f.corner + (f.d1 + f.d2) * f.r;
        let n = 8;
        let mut prev = f.corner + f.d1 * f.r;
        // Winding: make the fan counter-clockwise from above.
        let ccw = f.d1.cross(f.d2) < 0.0;
        for k in 1..=n {
            let a = k as f32 / n as f32 * (PI * 0.5);
            let p = centre - f.d2 * (f.r * a.cos()) - f.d1 * (f.r * a.sin());
            if ccw {
                m.tri(f.corner.v3(0.0), prev.v3(0.0), p.v3(0.0), ASPHALT, mt_road);
            } else {
                m.tri(f.corner.v3(0.0), p.v3(0.0), prev.v3(0.0), ASPHALT, mt_road);
            }
            prev = p;
        }
    }
    // Rect patches.
    for r in &c.rects {
        let cs = r.corners();
        match r.surf {
            Surf::Sidewalk => {
                let lo = v2(cs.iter().map(|p| p.x).fold(f32::MAX, f32::min), cs.iter().map(|p| p.z).fold(f32::MAX, f32::min));
                let hi = v2(cs.iter().map(|p| p.x).fold(f32::MIN, f32::max), cs.iter().map(|p| p.z).fold(f32::MIN, f32::max));
                m.box_mm3(lo.v3(GRASS_Y), hi.v3(SIDEWALK_H), [rgb(196, 190, 178), rgb(168, 164, 154), CONCRETE], mat(0.9, 0.0, 0.0, kind::CONCRETE));
            }
            _ => {
                // corners(): +u+w, +u-w, -u-w, -u+w ; +w is left of +u (north when u = east).
                flat_patch(&mut m, [cs[2], cs[1], cs[0], cs[3]], 0.0, 12.0, ASPHALT, mt_road);
            }
        }
        if r.curb != 0 {
            let u = r.ax;
            let w = r.ax.left();
            let e = CURB_W;
            if r.curb & 1 != 0 {
                kerb_box(&mut m, c, r.c + u * r.hu - w * (r.hw + e), r.c + u * r.hu + w * (r.hw + e), u);
            }
            if r.curb & 2 != 0 {
                kerb_box(&mut m, c, r.c - u * r.hu - w * (r.hw + e), r.c - u * r.hu + w * (r.hw + e), -u);
            }
            if r.curb & 4 != 0 {
                kerb_box(&mut m, c, r.c + w * r.hw - u * r.hu, r.c + w * r.hw + u * r.hu, w);
            }
            if r.curb & 8 != 0 {
                kerb_box(&mut m, c, r.c - w * r.hw - u * r.hu, r.c - w * r.hw + u * r.hu, -w);
            }
        }
    }
    // Kerbs along S-curves and cranks.
    for (i, road) in c.roads.iter().enumerate() {
        if road.curb {
            kerb_along(&mut m, c, i, 1.0);
            kerb_along(&mut m, c, i, -1.0);
        }
    }
    // Lane markings.
    for (i, road) in c.roads.iter().enumerate() {
        match road.lines {
            Lines::TwoLane => {
                paint_along(&mut m, c, i, 0.0, 0.15, Some((5.0, 5.0)), WHITE);
                paint_along(&mut m, c, i, road.hw - 0.3, 0.15, None, WHITE);
                paint_along(&mut m, c, i, -(road.hw - 0.3), 0.15, None, WHITE);
            }
            Lines::Edge => {
                paint_along(&mut m, c, i, road.hw - 0.3, 0.15, None, WHITE);
                paint_along(&mut m, c, i, -(road.hw - 0.3), 0.15, None, WHITE);
            }
            Lines::None => {}
        }
    }
    let mt_line = mat(0.75, 0.0, 0.0, kind::PAINTLINE);
    for s in &c.stop_lines {
        m.ground_quad(s.p, V2::from_yaw(s.yaw), s.half, 0.225, LINE_Y, WHITE, mt_line);
    }
    for cw in &c.crosswalks {
        let f = cw.f();
        let l = f.left();
        let mut o = -cw.half + 0.3;
        while o < cw.half - 0.2 {
            m.ground_quad(cw.p + l * o, f, 0.225, CROSSWALK_HD, LINE_Y, WHITE, mt_line);
            o += 0.9;
        }
    }
    // "Crosswalk ahead": an outlined diamond 5 m long and 1.5 m wide.
    for (p, yaw) in &c.diamonds {
        let f = V2::from_yaw(*yaw);
        let l = f.left();
        let tips = [*p + f * 2.5, *p + l * 0.75, *p - f * 2.5, *p - l * 0.75];
        for k in 0..4 {
            let (a, b) = (tips[k], tips[(k + 1) % 4]);
            let d = b - a;
            let len = d.len();
            m.ground_quad((a + b) * 0.5, d * (1.0 / len), 0.1, len * 0.5 + 0.05, LINE_Y, WHITE, mt_line);
        }
    }
    // Apron parking bay lines and start box.
    for i in 0..9 {
        let x = -36.0 + i as f32 * 3.2;
        m.ground_quad(v2(x, 78.0), v2(0.0, -1.0), 0.06, 3.0, LINE_Y, WHITE, mt_line);
    }
    m.ground_quad(v2(-23.2, 81.0), v2(1.0, 0.0), 0.06, 12.8, LINE_Y, WHITE, mt_line);
    // Helicopter pad: a ring with an H, the long bars along the parked aircraft (east-west).
    {
        let c = HELIPAD;
        let r = 11.0;
        let n = 56;
        for k in 0..n {
            let a = (k as f32 + 0.5) / n as f32 * TAU;
            let d = v2(a.cos(), a.sin());
            m.ground_quad(c + d * r, d.left(), 0.22, r * PI / n as f32 + 0.02, LINE_Y, YELLOW, mt_line);
        }
        for dz in [-2.2f32, 2.2] {
            m.ground_quad(c + v2(0.0, dz), v2(1.0, 0.0), 0.32, 3.6, LINE_Y, WHITE, mt_line);
        }
        m.ground_quad(c, v2(0.0, 1.0), 0.32, 2.2, LINE_Y, WHITE, mt_line);
    }
    // Bay outlines on tarmac for the large-vehicle parking strip.
    for x in [6.0f32, 22.0, 38.0] {
        m.ground_quad(v2(x, 78.6), v2(0.0, -1.0), 0.06, 1.9, LINE_Y, WHITE, mt_line);
    }
    m.ground_quad(v2(22.0, 80.5), v2(1.0, 0.0), 0.06, 16.0, LINE_Y, WHITE, mt_line);
    m.ground_quad(v2(22.0, 76.7), v2(1.0, 0.0), 0.06, 16.0, LINE_Y, WHITE, mt_line);

    // Poles, cones, posts, lamps and signals are props, drawn on their own (see `prop_mesh`);
    // only the signs painted on the road stay here.
    for s in &c.signs {
        if s.style == 2 {
            sign_post(&mut m, s);
        }
    }
    for (bc, half, h, style) in &c.buildings {
        building(&mut m, *bc, *half, *h, *style);
    }
    fence(&mut m);
    town(&mut m, c);
    level_crossing(&mut m, c);
    // Start / goal board near the start position.
    sign_post(&mut m, &Sign { p: v2(34.0, LOOP_Z + HW_MAIN + 1.4), yaw: 0.0, cell: 15, style: 1 });
    mountains(&mut m);
    m
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn world_builds() {
        let c = Course::build();
        let m = build_world(&c);
        assert!(m.v.len() > 20_000, "verts {}", m.v.len());
        assert_eq!(m.i.len() % 3, 0);
        assert!(m.i.iter().all(|&i| (i as usize) < m.v.len()));
        // All normals are finite unit vectors.
        for v in &m.v {
            let l = (v.nrm[0] * v.nrm[0] + v.nrm[1] * v.nrm[1] + v.nrm[2] * v.nrm[2]).sqrt();
            assert!((l - 1.0).abs() < 1e-3, "normal {:?}", v.nrm);
            assert!(v.pos.iter().all(|f| f.is_finite()));
        }
        eprintln!("world: {} verts, {} tris", m.v.len(), m.i.len() / 3);
    }
}
