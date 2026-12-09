//! Small linear-algebra toolkit (f32). Right-handed, Y up. A vehicle heading of
//! yaw = 0 faces north (-Z); positive yaw turns left (counter-clockwise from above).

use core::ops::{Add, AddAssign, Mul, Neg, Sub, SubAssign};

pub const PI: f32 = core::f32::consts::PI;
pub const TAU: f32 = PI * 2.0;
pub const DEG: f32 = PI / 180.0;

#[inline]
pub fn clamp(v: f32, lo: f32, hi: f32) -> f32 {
    if v < lo {
        lo
    } else if v > hi {
        hi
    } else {
        v
    }
}
#[inline]
pub fn lerp(a: f32, b: f32, t: f32) -> f32 {
    a + (b - a) * t
}
#[inline]
pub fn smoothstep(e0: f32, e1: f32, x: f32) -> f32 {
    let t = clamp((x - e0) / (e1 - e0), 0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}
/// Move `cur` toward `target` by at most `step`.
#[inline]
pub fn approach(cur: f32, target: f32, step: f32) -> f32 {
    if cur < target {
        (cur + step).min(target)
    } else {
        (cur - step).max(target)
    }
}
/// Wrap an angle to (-PI, PI].
#[inline]
pub fn wrap_angle(a: f32) -> f32 {
    let mut a = a % TAU;
    if a > PI {
        a -= TAU;
    } else if a <= -PI {
        a += TAU;
    }
    a
}
/// Exponential smoothing factor that is frame-rate independent.
#[inline]
pub fn damp(rate: f32, dt: f32) -> f32 {
    1.0 - (-rate * dt).exp()
}

// ---------------------------------------------------------------- V2 (x, z)

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct V2 {
    pub x: f32,
    pub z: f32,
}
#[inline]
pub const fn v2(x: f32, z: f32) -> V2 {
    V2 { x, z }
}
impl V2 {
    #[inline]
    pub fn dot(self, o: V2) -> f32 {
        self.x * o.x + self.z * o.z
    }
    /// 2D cross product (x, z). Positive when `o` is to the right of `self`
    /// as seen from above with north up.
    #[inline]
    pub fn cross(self, o: V2) -> f32 {
        self.x * o.z - self.z * o.x
    }
    #[inline]
    pub fn len(self) -> f32 {
        self.dot(self).sqrt()
    }
    #[inline]
    pub fn norm(self) -> V2 {
        let l = self.len();
        if l > 1e-9 {
            self * (1.0 / l)
        } else {
            v2(0.0, -1.0)
        }
    }
    /// The left-hand perpendicular (left of the travel direction).
    #[inline]
    pub fn left(self) -> V2 {
        v2(self.z, -self.x)
    }
    #[inline]
    pub fn dist(self, o: V2) -> f32 {
        (self - o).len()
    }
    /// Unit forward vector for a yaw angle.
    #[inline]
    pub fn from_yaw(yaw: f32) -> V2 {
        v2(-yaw.sin(), -yaw.cos())
    }
    /// Yaw angle of a direction vector.
    #[inline]
    pub fn yaw(self) -> f32 {
        (-self.x).atan2(-self.z)
    }
    #[inline]
    pub fn v3(self, y: f32) -> V3 {
        v3(self.x, y, self.z)
    }
}
impl Add for V2 {
    type Output = V2;
    #[inline]
    fn add(self, o: V2) -> V2 {
        v2(self.x + o.x, self.z + o.z)
    }
}
impl Sub for V2 {
    type Output = V2;
    #[inline]
    fn sub(self, o: V2) -> V2 {
        v2(self.x - o.x, self.z - o.z)
    }
}
impl Mul<f32> for V2 {
    type Output = V2;
    #[inline]
    fn mul(self, s: f32) -> V2 {
        v2(self.x * s, self.z * s)
    }
}
impl Neg for V2 {
    type Output = V2;
    #[inline]
    fn neg(self) -> V2 {
        v2(-self.x, -self.z)
    }
}

// ---------------------------------------------------------------- V3

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct V3 {
    pub x: f32,
    pub y: f32,
    pub z: f32,
}
#[inline]
pub const fn v3(x: f32, y: f32, z: f32) -> V3 {
    V3 { x, y, z }
}
impl V3 {
    pub const ZERO: V3 = v3(0.0, 0.0, 0.0);
    pub const UP: V3 = v3(0.0, 1.0, 0.0);
    #[inline]
    pub fn dot(self, o: V3) -> f32 {
        self.x * o.x + self.y * o.y + self.z * o.z
    }
    #[inline]
    pub fn cross(self, o: V3) -> V3 {
        v3(
            self.y * o.z - self.z * o.y,
            self.z * o.x - self.x * o.z,
            self.x * o.y - self.y * o.x,
        )
    }
    #[inline]
    pub fn len(self) -> f32 {
        self.dot(self).sqrt()
    }
    #[inline]
    pub fn len2(self) -> f32 {
        self.dot(self)
    }
    #[inline]
    pub fn norm(self) -> V3 {
        let l = self.len();
        if l > 1e-9 {
            self * (1.0 / l)
        } else {
            V3::UP
        }
    }
    #[inline]
    pub fn xz(self) -> V2 {
        v2(self.x, self.z)
    }
    #[inline]
    pub fn lerp(self, o: V3, t: f32) -> V3 {
        self + (o - self) * t
    }
    #[inline]
    pub fn mul_comp(self, o: V3) -> V3 {
        v3(self.x * o.x, self.y * o.y, self.z * o.z)
    }
}
impl Add for V3 {
    type Output = V3;
    #[inline]
    fn add(self, o: V3) -> V3 {
        v3(self.x + o.x, self.y + o.y, self.z + o.z)
    }
}
impl AddAssign for V3 {
    #[inline]
    fn add_assign(&mut self, o: V3) {
        *self = *self + o;
    }
}
impl Sub for V3 {
    type Output = V3;
    #[inline]
    fn sub(self, o: V3) -> V3 {
        v3(self.x - o.x, self.y - o.y, self.z - o.z)
    }
}
impl SubAssign for V3 {
    #[inline]
    fn sub_assign(&mut self, o: V3) {
        *self = *self - o;
    }
}
impl Mul<f32> for V3 {
    type Output = V3;
    #[inline]
    fn mul(self, s: f32) -> V3 {
        v3(self.x * s, self.y * s, self.z * s)
    }
}
impl Neg for V3 {
    type Output = V3;
    #[inline]
    fn neg(self) -> V3 {
        v3(-self.x, -self.y, -self.z)
    }
}

// ---------------------------------------------------------------- Quat

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Quat {
    pub x: f32,
    pub y: f32,
    pub z: f32,
    pub w: f32,
}
impl Default for Quat {
    fn default() -> Self {
        Quat::IDENT
    }
}
impl Quat {
    pub const IDENT: Quat = Quat { x: 0.0, y: 0.0, z: 0.0, w: 1.0 };
    pub fn axis_angle(axis: V3, angle: f32) -> Quat {
        let h = angle * 0.5;
        let s = h.sin();
        let a = axis.norm();
        Quat { x: a.x * s, y: a.y * s, z: a.z * s, w: h.cos() }
    }
    pub fn from_yaw(yaw: f32) -> Quat {
        Quat::axis_angle(V3::UP, yaw)
    }
    #[inline]
    pub fn mul(self, o: Quat) -> Quat {
        Quat {
            x: self.w * o.x + self.x * o.w + self.y * o.z - self.z * o.y,
            y: self.w * o.y - self.x * o.z + self.y * o.w + self.z * o.x,
            z: self.w * o.z + self.x * o.y - self.y * o.x + self.z * o.w,
            w: self.w * o.w - self.x * o.x - self.y * o.y - self.z * o.z,
        }
    }
    #[inline]
    pub fn conj(self) -> Quat {
        Quat { x: -self.x, y: -self.y, z: -self.z, w: self.w }
    }
    pub fn normalize(self) -> Quat {
        let l = (self.x * self.x + self.y * self.y + self.z * self.z + self.w * self.w).sqrt();
        if l < 1e-9 {
            return Quat::IDENT;
        }
        let k = 1.0 / l;
        Quat { x: self.x * k, y: self.y * k, z: self.z * k, w: self.w * k }
    }
    /// Rotate a vector by this quaternion.
    #[inline]
    pub fn rot(self, v: V3) -> V3 {
        let u = v3(self.x, self.y, self.z);
        let t = u.cross(v) * 2.0;
        v + t * self.w + u.cross(t)
    }
    /// Rotate a vector by the inverse of this quaternion.
    #[inline]
    pub fn inv_rot(self, v: V3) -> V3 {
        self.conj().rot(v)
    }
    /// Integrate an angular velocity (world space) over dt.
    pub fn integrate(self, w: V3, dt: f32) -> Quat {
        let dq = Quat { x: w.x, y: w.y, z: w.z, w: 0.0 }.mul(self);
        Quat {
            x: self.x + 0.5 * dt * dq.x,
            y: self.y + 0.5 * dt * dq.y,
            z: self.z + 0.5 * dt * dq.z,
            w: self.w + 0.5 * dt * dq.w,
        }
        .normalize()
    }
    /// Heading (yaw) of the rotated forward (-Z) axis.
    pub fn yaw(self) -> f32 {
        let f = self.rot(v3(0.0, 0.0, -1.0));
        (-f.x).atan2(-f.z)
    }
    pub fn slerp(self, mut o: Quat, t: f32) -> Quat {
        let mut d = self.x * o.x + self.y * o.y + self.z * o.z + self.w * o.w;
        if d < 0.0 {
            o = Quat { x: -o.x, y: -o.y, z: -o.z, w: -o.w };
            d = -d;
        }
        if d > 0.9995 {
            return Quat {
                x: lerp(self.x, o.x, t),
                y: lerp(self.y, o.y, t),
                z: lerp(self.z, o.z, t),
                w: lerp(self.w, o.w, t),
            }
            .normalize();
        }
        let th = d.acos();
        let s = th.sin();
        let a = ((1.0 - t) * th).sin() / s;
        let b = (t * th).sin() / s;
        Quat {
            x: self.x * a + o.x * b,
            y: self.y * a + o.y * b,
            z: self.z * a + o.z * b,
            w: self.w * a + o.w * b,
        }
    }
}

// ---------------------------------------------------------------- M4 (column-major)

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct M4(pub [f32; 16]);

impl M4 {
    pub const IDENT: M4 = M4([
        1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
    ]);

    pub fn mul(&self, o: &M4) -> M4 {
        let a = &self.0;
        let b = &o.0;
        let mut r = [0.0f32; 16];
        for c in 0..4 {
            for row in 0..4 {
                r[c * 4 + row] = a[row] * b[c * 4]
                    + a[4 + row] * b[c * 4 + 1]
                    + a[8 + row] * b[c * 4 + 2]
                    + a[12 + row] * b[c * 4 + 3];
            }
        }
        M4(r)
    }

    pub fn translate(t: V3) -> M4 {
        let mut m = M4::IDENT;
        m.0[12] = t.x;
        m.0[13] = t.y;
        m.0[14] = t.z;
        m
    }

    pub fn scale(s: V3) -> M4 {
        let mut m = M4::IDENT;
        m.0[0] = s.x;
        m.0[5] = s.y;
        m.0[10] = s.z;
        m
    }

    /// Rotation + translation.
    pub fn from_rt(q: Quat, t: V3) -> M4 {
        let x = q.rot(v3(1.0, 0.0, 0.0));
        let y = q.rot(v3(0.0, 1.0, 0.0));
        let z = q.rot(v3(0.0, 0.0, 1.0));
        M4([
            x.x, x.y, x.z, 0.0, y.x, y.y, y.z, 0.0, z.x, z.y, z.z, 0.0, t.x, t.y, t.z, 1.0,
        ])
    }

    pub fn from_rts(q: Quat, t: V3, s: V3) -> M4 {
        let x = q.rot(v3(1.0, 0.0, 0.0)) * s.x;
        let y = q.rot(v3(0.0, 1.0, 0.0)) * s.y;
        let z = q.rot(v3(0.0, 0.0, 1.0)) * s.z;
        M4([
            x.x, x.y, x.z, 0.0, y.x, y.y, y.z, 0.0, z.x, z.y, z.z, 0.0, t.x, t.y, t.z, 1.0,
        ])
    }

    /// Build from basis vectors (columns) and origin.
    pub fn from_basis(x: V3, y: V3, z: V3, t: V3) -> M4 {
        M4([
            x.x, x.y, x.z, 0.0, y.x, y.y, y.z, 0.0, z.x, z.y, z.z, 0.0, t.x, t.y, t.z, 1.0,
        ])
    }

    #[inline]
    pub fn point(&self, p: V3) -> V3 {
        let m = &self.0;
        v3(
            m[0] * p.x + m[4] * p.y + m[8] * p.z + m[12],
            m[1] * p.x + m[5] * p.y + m[9] * p.z + m[13],
            m[2] * p.x + m[6] * p.y + m[10] * p.z + m[14],
        )
    }
    #[inline]
    pub fn dir(&self, p: V3) -> V3 {
        let m = &self.0;
        v3(
            m[0] * p.x + m[4] * p.y + m[8] * p.z,
            m[1] * p.x + m[5] * p.y + m[9] * p.z,
            m[2] * p.x + m[6] * p.y + m[10] * p.z,
        )
    }

    /// Right-handed view matrix looking from `eye` toward `target`.
    pub fn look_at(eye: V3, target: V3, up: V3) -> M4 {
        let f = (target - eye).norm();
        let mut s = f.cross(up);
        if s.len2() < 1e-10 {
            s = f.cross(v3(0.0, 0.0, -1.0));
        }
        let s = s.norm();
        let u = s.cross(f);
        M4([
            s.x, u.x, -f.x, 0.0, s.y, u.y, -f.y, 0.0, s.z, u.z, -f.z, 0.0,
            -s.dot(eye), -u.dot(eye), f.dot(eye), 1.0,
        ])
    }

    /// Reversed-Z perspective with an infinite far plane (depth 1 at near, 0 at infinity).
    pub fn perspective_rev(fov_y: f32, aspect: f32, near: f32) -> M4 {
        let f = 1.0 / (fov_y * 0.5).tan();
        M4([
            f / aspect, 0.0, 0.0, 0.0, 0.0, f, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0, 0.0, 0.0, near, 0.0,
        ])
    }

    /// Orthographic projection with depth 0 (near) .. 1 (far).
    pub fn ortho(l: f32, r: f32, b: f32, t: f32, n: f32, f: f32) -> M4 {
        M4([
            2.0 / (r - l), 0.0, 0.0, 0.0,
            0.0, 2.0 / (t - b), 0.0, 0.0,
            0.0, 0.0, -1.0 / (f - n), 0.0,
            -(r + l) / (r - l), -(t + b) / (t - b), -n / (f - n), 1.0,
        ])
    }

    /// General 4x4 inverse (returns identity if singular).
    pub fn inverse(&self) -> M4 {
        let m = &self.0;
        let mut inv = [0.0f32; 16];
        inv[0] = m[5] * m[10] * m[15] - m[5] * m[11] * m[14] - m[9] * m[6] * m[15]
            + m[9] * m[7] * m[14] + m[13] * m[6] * m[11] - m[13] * m[7] * m[10];
        inv[4] = -m[4] * m[10] * m[15] + m[4] * m[11] * m[14] + m[8] * m[6] * m[15]
            - m[8] * m[7] * m[14] - m[12] * m[6] * m[11] + m[12] * m[7] * m[10];
        inv[8] = m[4] * m[9] * m[15] - m[4] * m[11] * m[13] - m[8] * m[5] * m[15]
            + m[8] * m[7] * m[13] + m[12] * m[5] * m[11] - m[12] * m[7] * m[9];
        inv[12] = -m[4] * m[9] * m[14] + m[4] * m[10] * m[13] + m[8] * m[5] * m[14]
            - m[8] * m[6] * m[13] - m[12] * m[5] * m[10] + m[12] * m[6] * m[9];
        inv[1] = -m[1] * m[10] * m[15] + m[1] * m[11] * m[14] + m[9] * m[2] * m[15]
            - m[9] * m[3] * m[14] - m[13] * m[2] * m[11] + m[13] * m[3] * m[10];
        inv[5] = m[0] * m[10] * m[15] - m[0] * m[11] * m[14] - m[8] * m[2] * m[15]
            + m[8] * m[3] * m[14] + m[12] * m[2] * m[11] - m[12] * m[3] * m[10];
        inv[9] = -m[0] * m[9] * m[15] + m[0] * m[11] * m[13] + m[8] * m[1] * m[15]
            - m[8] * m[3] * m[13] - m[12] * m[1] * m[11] + m[12] * m[3] * m[9];
        inv[13] = m[0] * m[9] * m[14] - m[0] * m[10] * m[13] - m[8] * m[1] * m[14]
            + m[8] * m[2] * m[13] + m[12] * m[1] * m[10] - m[12] * m[2] * m[9];
        inv[2] = m[1] * m[6] * m[15] - m[1] * m[7] * m[14] - m[5] * m[2] * m[15]
            + m[5] * m[3] * m[14] + m[13] * m[2] * m[7] - m[13] * m[3] * m[6];
        inv[6] = -m[0] * m[6] * m[15] + m[0] * m[7] * m[14] + m[4] * m[2] * m[15]
            - m[4] * m[3] * m[14] - m[12] * m[2] * m[7] + m[12] * m[3] * m[6];
        inv[10] = m[0] * m[5] * m[15] - m[0] * m[7] * m[13] - m[4] * m[1] * m[15]
            + m[4] * m[3] * m[13] + m[12] * m[1] * m[7] - m[12] * m[3] * m[5];
        inv[14] = -m[0] * m[5] * m[14] + m[0] * m[6] * m[13] + m[4] * m[1] * m[14]
            - m[4] * m[2] * m[13] - m[12] * m[1] * m[6] + m[12] * m[2] * m[5];
        inv[3] = -m[1] * m[6] * m[11] + m[1] * m[7] * m[10] + m[5] * m[2] * m[11]
            - m[5] * m[3] * m[10] - m[9] * m[2] * m[7] + m[9] * m[3] * m[6];
        inv[7] = m[0] * m[6] * m[11] - m[0] * m[7] * m[10] - m[4] * m[2] * m[11]
            + m[4] * m[3] * m[10] + m[8] * m[2] * m[7] - m[8] * m[3] * m[6];
        inv[11] = -m[0] * m[5] * m[11] + m[0] * m[7] * m[9] + m[4] * m[1] * m[11]
            - m[4] * m[3] * m[9] - m[8] * m[1] * m[7] + m[8] * m[3] * m[5];
        inv[15] = m[0] * m[5] * m[10] - m[0] * m[6] * m[9] - m[4] * m[1] * m[10]
            + m[4] * m[2] * m[9] + m[8] * m[1] * m[6] - m[8] * m[2] * m[5];
        let det = m[0] * inv[0] + m[1] * inv[4] + m[2] * inv[8] + m[3] * inv[12];
        if det.abs() < 1e-20 {
            return M4::IDENT;
        }
        let k = 1.0 / det;
        for v in inv.iter_mut() {
            *v *= k;
        }
        M4(inv)
    }
}

/// Tiny deterministic PRNG (xorshift32) for procedural placement.
#[derive(Clone, Copy)]
pub struct Rng(pub u32);
impl Rng {
    pub fn next_u32(&mut self) -> u32 {
        let mut x = self.0;
        x ^= x << 13;
        x ^= x >> 17;
        x ^= x << 5;
        self.0 = x;
        x
    }
    /// Uniform in [0, 1).
    pub fn f(&mut self) -> f32 {
        (self.next_u32() >> 8) as f32 / 16_777_216.0
    }
    pub fn range(&mut self, lo: f32, hi: f32) -> f32 {
        lo + (hi - lo) * self.f()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn yaw_convention() {
        let f = V2::from_yaw(0.0);
        assert!((f.x).abs() < 1e-6 && (f.z + 1.0).abs() < 1e-6);
        // +90 degrees turns left: north -> west.
        let w = V2::from_yaw(90.0 * DEG);
        assert!((w.x + 1.0).abs() < 1e-6 && w.z.abs() < 1e-6);
        assert!((w.yaw() - 90.0 * DEG).abs() < 1e-5);
        // Left of north is west.
        let l = V2::from_yaw(0.0).left();
        assert!((l.x + 1.0).abs() < 1e-6);
        let q = Quat::from_yaw(0.7);
        assert!((q.yaw() - 0.7).abs() < 1e-5);
        let f3 = q.rot(v3(0.0, 0.0, -1.0));
        let f2 = V2::from_yaw(0.7);
        assert!((f3.x - f2.x).abs() < 1e-5 && (f3.z - f2.z).abs() < 1e-5);
    }

    #[test]
    fn inverse_roundtrip() {
        let m = M4::perspective_rev(1.0, 1.6, 0.1)
            .mul(&M4::look_at(v3(3.0, 4.0, 5.0), v3(0.0, 1.0, 0.0), V3::UP));
        let i = m.inverse();
        let p = m.mul(&i);
        for k in 0..16 {
            let e = if k % 5 == 0 { 1.0 } else { 0.0 };
            assert!((p.0[k] - e).abs() < 1e-3, "{k}: {}", p.0[k]);
        }
    }
}
