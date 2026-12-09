//! Debug helper: draw a lesson route and the demonstration driver's swept path.
//! args: out.ppm lesson spec cx cz half scale
use engine::course::*;
use engine::lesson::*;
use engine::math::*;
use engine::vehicle::specs;
use std::io::Write;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let out = &a[1];
    let id: usize = a[2].parse().unwrap();
    let si: usize = a[3].parse().unwrap();
    let cx: f32 = a[4].parse().unwrap();
    let cz: f32 = a[5].parse().unwrap();
    let half: f32 = a[6].parse().unwrap();
    let scale: f32 = a[7].parse().unwrap();
    let c = Course::build();
    let specs = specs();
    let spec = &specs[si];
    let (x0, z0) = (cx - half, cz - half);
    let w = (2.0 * half * scale) as usize;
    let h = w;
    let mut img = vec![0u8; w * h * 3];
    for j in 0..h {
        for i in 0..w {
            let p = v2(x0 + (i as f32 + 0.5) / scale, z0 + (j as f32 + 0.5) / scale);
            let col = match c.ground(p).surf {
                Surf::Grass => [96u8, 150, 80],
                Surf::Road => [70, 72, 78],
                Surf::Curb => [235, 235, 225],
                Surf::Sidewalk => [190, 180, 165],
            };
            let o = (j * w + i) * 3;
            img[o..o + 3].copy_from_slice(&col);
        }
    }
    let mut dot = |p: V2, r: f32, col: [u8; 3]| {
        let px = ((p.x - x0) * scale) as i32;
        let pz = ((p.z - z0) * scale) as i32;
        let rr = (r * scale) as i32;
        for dz in -rr..=rr {
            for dx in -rr..=rr {
                if dx * dx + dz * dz <= rr * rr {
                    let (x, z) = (px + dx, pz + dz);
                    if x >= 0 && z >= 0 && (x as usize) < w && (z as usize) < h {
                        let o = (z as usize * w + x as usize) * 3;
                        img[o..o + 3].copy_from_slice(&col);
                    }
                }
            }
        }
    };
    for p in &c.poles {
        dot(*p, 0.12, [255, 60, 60]);
    }
    let r = run_demo(id, si, 900.0, 0.0).expect("lesson");
    for leg in &r.run.lesson.legs {
        for p in &leg.pts {
            dot(*p, 0.04, if leg.reverse { [255, 140, 0] } else { [60, 140, 255] });
        }
    }
    for (o, yaw, lat, st, v) in &r.trace {
        if (o.x - cx).abs() < half && (o.z - cz).abs() < half && std::env::var("TRACE").is_ok() {
            println!("x {:7.2} z {:7.2} yaw {:6.1} lat {:5.2} steer {:5.2} v {:4.2}", o.x, o.z, yaw / DEG, lat, st, v);
        }
        let f = V2::from_yaw(*yaw);
        let l = f.left();
        // Body corners.
        for (dz, dx) in [(spec.front, 1.0f32), (spec.front, -1.0), (spec.rear, 1.0), (spec.rear, -1.0)] {
            dot(*o - f * dz + l * (dx * spec.half_width()), 0.03, [255, 240, 80]);
        }
        for ax in &spec.axles {
            for sd in [-1.0f32, 1.0] {
                dot(*o - f * ax.z + l * (sd * ax.track * 0.5), 0.03, [20, 20, 20]);
            }
        }
    }
    for p in &r.run.log_pos {
        dot(*p, 0.25, [255, 0, 255]);
    }
    println!(
        "done={} failed={} score={} log={:?}",
        r.run.done,
        r.run.failed,
        r.run.score,
        r.run.log.iter().map(|(e, _)| EVENTS[*e as usize].0).collect::<Vec<_>>()
    );
    let mut f = std::fs::File::create(out).unwrap();
    write!(f, "P6\n{} {}\n255\n", w, h).unwrap();
    f.write_all(&img).unwrap();
}
