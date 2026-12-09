//! Debug helper: rasterise the course to a PPM image (stdout path argument).
use engine::course::*;
use engine::math::*;
use std::io::Write;

fn main() {
    let out = std::env::args().nth(1).expect("output path");
    let scale: f32 = std::env::args().nth(2).and_then(|s| s.parse().ok()).unwrap_or(4.0);
    let c = Course::build();
    let (x0, x1, z0, z1) = (LOT_X0 - 4.0, LOT_X1 + 4.0, LOT_Z0 - 4.0, LOT_Z1 + 4.0);
    let w = ((x1 - x0) * scale) as usize;
    let h = ((z1 - z0) * scale) as usize;
    let mut img = vec![0u8; w * h * 3];
    for j in 0..h {
        for i in 0..w {
            let p = v2(x0 + (i as f32 + 0.5) / scale, z0 + (j as f32 + 0.5) / scale);
            let g = c.ground(p);
            let mut col = match g.surf {
                Surf::Grass => [96u8, 150, 80],
                Surf::Road => [70, 72, 78],
                Surf::Curb => [235, 235, 225],
                Surf::Sidewalk => [190, 180, 165],
            };
            if g.h > 0.2 {
                let k = (g.h / HILL_H * 80.0) as u8;
                col = [col[0].saturating_add(k), col[1].saturating_add(k / 2), col[2]];
            }
            let o = (j * w + i) * 3;
            img[o..o + 3].copy_from_slice(&col);
        }
    }
    let mut dot = |p: V2, r: f32, col: [u8; 3]| {
        let cx = ((p.x - x0) * scale) as i32;
        let cz = ((p.z - z0) * scale) as i32;
        let rr = (r * scale).max(1.0) as i32;
        for dz in -rr..=rr {
            for dx in -rr..=rr {
                if dx * dx + dz * dz <= rr * rr {
                    let (x, z) = (cx + dx, cz + dz);
                    if x >= 0 && z >= 0 && (x as usize) < w && (z as usize) < h {
                        let o = (z as usize * w + x as usize) * 3;
                        img[o..o + 3].copy_from_slice(&col);
                    }
                }
            }
        }
    };
    for t in &c.trees {
        dot(t.p, 1.2 * t.scale, [30, 90, 40]);
    }
    for p in &c.poles {
        dot(*p, 0.25, [255, 60, 60]);
    }
    for s in &c.signs {
        dot(s.p, 0.35, if s.style == 2 { [255, 255, 255] } else { [250, 220, 40] });
    }
    for s in &c.stop_lines {
        let l = V2::from_yaw(s.yaw).left();
        let mut k = -s.half;
        while k <= s.half {
            dot(s.p + l * k, 0.15, [255, 255, 255]);
            k += 0.2;
        }
    }
    for s in &c.signals {
        dot(s.pole, 0.4, [40, 40, 255]);
        dot(s.head, 0.3, [40, 255, 255]);
    }
    for (p, _) in &c.lamps {
        dot(*p, 0.3, [255, 160, 0]);
    }
    for (p, _) in &c.xing_posts {
        dot(*p, 0.4, [255, 0, 255]);
    }
    for o in &c.obbs {
        let cs = o.corners();
        for k in 0..4 {
            let (a, b) = (cs[k], cs[(k + 1) % 4]);
            let n = (a.dist(b) * scale) as usize + 1;
            for q in 0..=n {
                dot(a + (b - a) * (q as f32 / n as f32), 0.1, [120, 60, 30]);
            }
        }
    }
    let mut f = std::fs::File::create(&out).unwrap();
    write!(f, "P6\n{} {}\n255\n", w, h).unwrap();
    f.write_all(&img).unwrap();
}
