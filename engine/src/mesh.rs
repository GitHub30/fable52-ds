//! Mesh container and procedural-geometry helpers. Everything the renderer draws
//! is generated here at start-up; no model files are loaded.

use crate::math::*;

/// 32-byte vertex shared with the WGSL shaders.
#[repr(C)]
#[derive(Clone, Copy, Debug, Default)]
pub struct Vertex {
    pub pos: [f32; 3],
    pub nrm: [f32; 3],
    /// sRGB colour, bytes r, g, b, a.
    pub col: u32,
    /// Material bytes: roughness, metallic, emissive, kind.
    pub mat: u32,
}

/// Material kinds understood by the fragment shader.
pub mod kind {
    pub const PLAIN: u32 = 0;
    /// Vehicle paint: multiplied by the instance tint.
    pub const PAINT: u32 = 1;
    pub const ASPHALT: u32 = 2;
    pub const GRASS: u32 = 3;
    /// Textured from the sign atlas; uv stored in colour r/g (unit = 1/240).
    pub const ATLAS: u32 = 4;
    /// Mirror surface; uv in colour r/g, mirror index in colour b.
    pub const MIRROR: u32 = 5;
    pub const GLASS: u32 = 6;
    pub const FOLIAGE: u32 = 7;
    /// Lamp channels 0..7: emissive scaled by the instance lamp values.
    pub const LAMP0: u32 = 8;
    pub const CONCRETE: u32 = 16;
    /// Animated guidance marker.
    pub const GUIDE: u32 = 17;
    pub const PAINTLINE: u32 = 18;
    pub const TYRE: u32 = 19;
    pub const WINDOWS: u32 = 20;
    /// Emissive only at night (street lamps).
    pub const NIGHTLAMP: u32 = 21;
}

#[inline]
pub const fn rgb(r: u8, g: u8, b: u8) -> u32 {
    (r as u32) | ((g as u32) << 8) | ((b as u32) << 16) | (255u32 << 24)
}
#[inline]
pub const fn rgba(r: u8, g: u8, b: u8, a: u8) -> u32 {
    (r as u32) | ((g as u32) << 8) | ((b as u32) << 16) | ((a as u32) << 24)
}
/// Material word: roughness and metallic in 0..1, emissive 0..1, kind id.
#[inline]
pub fn mat(rough: f32, metal: f32, emissive: f32, kind: u32) -> u32 {
    let q = |v: f32| (clamp(v, 0.0, 1.0) * 255.0 + 0.5) as u32;
    q(rough) | (q(metal) << 8) | (q(emissive) << 16) | (kind << 24)
}
/// Scale an sRGB colour's brightness.
pub fn shade(c: u32, k: f32) -> u32 {
    let f = |s: u32| (clamp(((c >> s) & 255) as f32 * k, 0.0, 255.0)) as u32;
    f(0) | (f(8) << 8) | (f(16) << 16) | (c & 0xff00_0000)
}

#[derive(Clone, Default)]
pub struct Mesh {
    pub v: Vec<Vertex>,
    pub i: Vec<u32>,
}

impl Mesh {
    pub fn new() -> Mesh {
        Mesh { v: Vec::new(), i: Vec::new() }
    }

    #[inline]
    pub fn vert(&mut self, p: V3, n: V3, col: u32, mat: u32) -> u32 {
        let id = self.v.len() as u32;
        self.v.push(Vertex { pos: [p.x, p.y, p.z], nrm: [n.x, n.y, n.z], col, mat });
        id
    }

    /// Flat triangle, counter-clockwise when seen from the front.
    pub fn tri(&mut self, a: V3, b: V3, c: V3, col: u32, mat: u32) {
        let n = (b - a).cross(c - a).norm();
        let i0 = self.vert(a, n, col, mat);
        self.vert(b, n, col, mat);
        self.vert(c, n, col, mat);
        self.i.extend_from_slice(&[i0, i0 + 1, i0 + 2]);
    }

    /// Flat quad a-b-c-d, counter-clockwise when seen from the front.
    pub fn quad(&mut self, a: V3, b: V3, c: V3, d: V3, col: u32, mat: u32) {
        let mut n = (b - a).cross(c - a);
        if n.len2() < 1e-12 {
            n = (c - a).cross(d - a);
        }
        let n = n.norm();
        self.quad_n(a, b, c, d, n, col, mat);
    }

    pub fn quad_n(&mut self, a: V3, b: V3, c: V3, d: V3, n: V3, col: u32, mat: u32) {
        let i0 = self.vert(a, n, col, mat);
        self.vert(b, n, col, mat);
        self.vert(c, n, col, mat);
        self.vert(d, n, col, mat);
        self.i.extend_from_slice(&[i0, i0 + 1, i0 + 2, i0, i0 + 2, i0 + 3]);
    }

    /// Quad with per-corner colours (used for atlas/mirror uv encoding).
    pub fn quad_c(&mut self, p: [V3; 4], c: [u32; 4], mat: u32) {
        let n = (p[1] - p[0]).cross(p[2] - p[0]).norm();
        let i0 = self.v.len() as u32;
        for k in 0..4 {
            self.vert(p[k], n, c[k], mat);
        }
        self.i.extend_from_slice(&[i0, i0 + 1, i0 + 2, i0, i0 + 2, i0 + 3]);
    }

    /// Horizontal quad on the ground plane given by a centre, forward direction and half sizes.
    pub fn ground_quad(&mut self, c: V2, fwd: V2, half_w: f32, half_l: f32, y: f32, col: u32, mat: u32) {
        let l = fwd.left();
        let a = c - fwd * half_l + l * half_w;
        let b = c - fwd * half_l - l * half_w;
        let cc = c + fwd * half_l - l * half_w;
        let d = c + fwd * half_l + l * half_w;
        self.quad_n(a.v3(y), b.v3(y), cc.v3(y), d.v3(y), V3::UP, col, mat);
    }

    /// Oriented box. `m` maps the unit-ish local box (centre origin, half extents `h`) to the mesh.
    pub fn boxm(&mut self, m: &M4, h: V3, col: u32, mat: u32) {
        let p = |x: f32, y: f32, z: f32| m.point(v3(x * h.x, y * h.y, z * h.z));
        let c = [
            p(-1.0, -1.0, -1.0), p(1.0, -1.0, -1.0), p(1.0, 1.0, -1.0), p(-1.0, 1.0, -1.0),
            p(-1.0, -1.0, 1.0), p(1.0, -1.0, 1.0), p(1.0, 1.0, 1.0), p(-1.0, 1.0, 1.0),
        ];
        self.quad(c[1], c[0], c[3], c[2], col, mat); // -z
        self.quad(c[4], c[5], c[6], c[7], col, mat); // +z
        self.quad(c[0], c[4], c[7], c[3], col, mat); // -x
        self.quad(c[5], c[1], c[2], c[6], col, mat); // +x
        self.quad(c[3], c[7], c[6], c[2], col, mat); // +y
        self.quad(c[0], c[1], c[5], c[4], col, mat); // -y
    }

    /// Axis-aligned box from min/max corners.
    pub fn box_mm(&mut self, min: V3, max: V3, col: u32, mat: u32) {
        let c = (min + max) * 0.5;
        let h = (max - min) * 0.5;
        self.boxm(&M4::translate(c), h, col, mat);
    }

    /// Axis-aligned box with separately coloured faces: [top, sides, bottom].
    pub fn box_mm3(&mut self, min: V3, max: V3, cols: [u32; 3], mat: u32) {
        let (a, b) = (min, max);
        let c = [
            v3(a.x, a.y, a.z), v3(b.x, a.y, a.z), v3(b.x, b.y, a.z), v3(a.x, b.y, a.z),
            v3(a.x, a.y, b.z), v3(b.x, a.y, b.z), v3(b.x, b.y, b.z), v3(a.x, b.y, b.z),
        ];
        self.quad(c[1], c[0], c[3], c[2], cols[1], mat);
        self.quad(c[4], c[5], c[6], c[7], cols[1], mat);
        self.quad(c[0], c[4], c[7], c[3], cols[1], mat);
        self.quad(c[5], c[1], c[2], c[6], cols[1], mat);
        self.quad(c[3], c[7], c[6], c[2], cols[0], mat);
        self.quad(c[0], c[1], c[5], c[4], cols[2], mat);
    }

    /// Frustum/cylinder along local +Y from y=0 (radius r0) to y=h (radius r1), smooth sides.
    pub fn frustum(&mut self, m: &M4, r0: f32, r1: f32, h: f32, segs: u32, col: u32, mat: u32, caps: bool) {
        let base = self.v.len() as u32;
        let slope = (r0 - r1) / h.max(1e-6);
        for s in 0..=segs {
            let a = s as f32 / segs as f32 * TAU;
            let (sn, cs) = a.sin_cos();
            let n = m.dir(v3(cs, slope, sn)).norm();
            self.vert(m.point(v3(cs * r0, 0.0, sn * r0)), n, col, mat);
            self.vert(m.point(v3(cs * r1, h, sn * r1)), n, col, mat);
        }
        for s in 0..segs {
            let i = base + s * 2;
            self.i.extend_from_slice(&[i, i + 1, i + 3, i, i + 3, i + 2]);
        }
        if caps {
            let up = m.dir(V3::UP).norm();
            if r1 > 1e-5 {
                let c = self.vert(m.point(v3(0.0, h, 0.0)), up, col, mat);
                let b = self.v.len() as u32;
                for s in 0..=segs {
                    let a = s as f32 / segs as f32 * TAU;
                    self.vert(m.point(v3(a.cos() * r1, h, a.sin() * r1)), up, col, mat);
                }
                for s in 0..segs {
                    self.i.extend_from_slice(&[c, b + s + 1, b + s]);
                }
            }
            if r0 > 1e-5 {
                let c = self.vert(m.point(V3::ZERO), -up, col, mat);
                let b = self.v.len() as u32;
                for s in 0..=segs {
                    let a = s as f32 / segs as f32 * TAU;
                    self.vert(m.point(v3(a.cos() * r0, 0.0, a.sin() * r0)), -up, col, mat);
                }
                for s in 0..segs {
                    self.i.extend_from_slice(&[c, b + s, b + s + 1]);
                }
            }
        }
    }

    /// Smooth ellipsoid centred at the local origin with radii `r`.
    pub fn ellipsoid(&mut self, m: &M4, r: V3, segs: u32, rings: u32, col: u32, mat: u32) {
        let base = self.v.len() as u32;
        for j in 0..=rings {
            let phi = j as f32 / rings as f32 * PI;
            let (sp, cp) = phi.sin_cos();
            for s in 0..=segs {
                let th = s as f32 / segs as f32 * TAU;
                let (st, ct) = th.sin_cos();
                let u = v3(sp * ct, cp, sp * st);
                let n = m.dir(v3(u.x / r.x, u.y / r.y, u.z / r.z)).norm();
                self.vert(m.point(u.mul_comp(r)), n, col, mat);
            }
        }
        let w = segs + 1;
        for j in 0..rings {
            for s in 0..segs {
                let a = base + j * w + s;
                let b = a + w;
                self.i.extend_from_slice(&[a, a + 1, b + 1, a, b + 1, b]);
            }
        }
    }

    /// Disc facing local +Y at height y.
    pub fn disc(&mut self, m: &M4, r: f32, y: f32, segs: u32, col: u32, mat: u32) {
        let up = m.dir(V3::UP).norm();
        let c = self.vert(m.point(v3(0.0, y, 0.0)), up, col, mat);
        let b = self.v.len() as u32;
        for s in 0..=segs {
            let a = s as f32 / segs as f32 * TAU;
            self.vert(m.point(v3(a.cos() * r, y, a.sin() * r)), up, col, mat);
        }
        for s in 0..segs {
            self.i.extend_from_slice(&[c, b + s + 1, b + s]);
        }
    }

    /// Append another mesh transformed by `m`.
    pub fn append(&mut self, o: &Mesh, m: &M4) {
        let base = self.v.len() as u32;
        for v in &o.v {
            let p = m.point(v3(v.pos[0], v.pos[1], v.pos[2]));
            let n = m.dir(v3(v.nrm[0], v.nrm[1], v.nrm[2])).norm();
            self.v.push(Vertex { pos: [p.x, p.y, p.z], nrm: [n.x, n.y, n.z], col: v.col, mat: v.mat });
        }
        self.i.extend(o.i.iter().map(|i| i + base));
    }

    /// Append with a tint override (keeps material).
    pub fn append_tinted(&mut self, o: &Mesh, m: &M4, k: f32) {
        let start = self.v.len();
        self.append(o, m);
        for v in &mut self.v[start..] {
            v.col = shade(v.col, k);
        }
    }

    /// Recompute normals so faces meeting at less than `crease_deg` blend smoothly.
    /// Works on meshes built from flat faces (each face owns its vertices).
    pub fn smooth(&mut self, crease_deg: f32) {
        let n = self.v.len();
        if n == 0 {
            return;
        }
        let cos_t = (crease_deg * DEG).cos();
        // Area weight per vertex (sum of adjacent triangle areas).
        let mut area = vec![0.0f32; n];
        for t in self.i.chunks_exact(3) {
            let p = |k: usize| {
                let v = &self.v[t[k] as usize].pos;
                v3(v[0], v[1], v[2])
            };
            let a = (p(1) - p(0)).cross(p(2) - p(0)).len() * 0.5;
            for k in 0..3 {
                area[t[k] as usize] += a;
            }
        }
        let key = |v: &Vertex| {
            let q = |f: f32| (f * 4000.0).round() as i32;
            (q(v.pos[0]), q(v.pos[1]), q(v.pos[2]))
        };
        let mut order: Vec<u32> = (0..n as u32).collect();
        order.sort_by_key(|&i| key(&self.v[i as usize]));
        let old: Vec<V3> = self.v.iter().map(|v| v3(v.nrm[0], v.nrm[1], v.nrm[2])).collect();
        let mut s = 0;
        while s < n {
            let k0 = key(&self.v[order[s] as usize]);
            let mut e = s + 1;
            while e < n && key(&self.v[order[e] as usize]) == k0 {
                e += 1;
            }
            for a in s..e {
                let ia = order[a] as usize;
                let mut acc = V3::ZERO;
                for b in s..e {
                    let ib = order[b] as usize;
                    if old[ia].dot(old[ib]) >= cos_t {
                        acc += old[ib] * area[ib].max(1e-9);
                    }
                }
                let nn = acc.norm();
                self.v[ia].nrm = [nn.x, nn.y, nn.z];
            }
            s = e;
        }
    }

    /// Translate all vertices.
    pub fn offset(&mut self, d: V3) {
        for v in &mut self.v {
            v.pos[0] += d.x;
            v.pos[1] += d.y;
            v.pos[2] += d.z;
        }
    }

    /// Axis-aligned bounds.
    pub fn bounds(&self) -> (V3, V3) {
        let mut lo = v3(f32::MAX, f32::MAX, f32::MAX);
        let mut hi = v3(f32::MIN, f32::MIN, f32::MIN);
        for v in &self.v {
            lo = v3(lo.x.min(v.pos[0]), lo.y.min(v.pos[1]), lo.z.min(v.pos[2]));
            hi = v3(hi.x.max(v.pos[0]), hi.y.max(v.pos[1]), hi.z.max(v.pos[2]));
        }
        (lo, hi)
    }
}

/// Encode an atlas/mirror uv (0..1) and extra byte into a vertex colour.
#[inline]
pub fn uv_col(u: f32, v: f32, extra: u8) -> u32 {
    let q = |f: f32| (clamp(f, 0.0, 1.0) * 240.0 + 0.5) as u32;
    q(u) | (q(v) << 8) | ((extra as u32) << 16) | (255 << 24)
}
