//! Vehicle specifications and procedurally generated vehicle meshes.
//!
//! Design coordinates: origin on the ground below the middle of the wheelbase,
//! +X right, +Y up, front towards -Z. Japanese right-hand drive.

use crate::math::*;
use crate::mesh::*;
use crate::world_mesh::atlas_quad;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Class {
    Car,
    Large,
    /// Helicopter: flies in free roaming, takes no lessons.
    Air,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Body {
    Hatch,
    Kei,
    TruckMid,
    TruckLarge,
    Bus,
    Heli,
}

#[derive(Clone, Copy, Debug)]
pub struct Axle {
    pub z: f32,
    pub track: f32,
    pub steer: bool,
    pub drive: bool,
    pub dual: bool,
    /// Share of the total brake force on this axle.
    pub brake: f32,
    pub pbrake: bool,
}

/// Tandem-rotor helicopter data.
#[derive(Clone, Copy, Debug)]
pub struct Air {
    /// Rotor hubs: position in design coordinates, forward tilt of the shaft (rad),
    /// turning direction and phase.
    pub rotors: [(V3, f32, f32, f32); 2],
    pub rotor_r: f32,
    /// Rotor speed at full power (rad/s).
    pub rotor_speed: f32,
    pub max_speed: f32,
    pub max_climb: f32,
    pub ceiling: f32,
}

#[derive(Clone, Debug)]
pub struct Spec {
    pub key: &'static str,
    pub class: Class,
    pub body: Body,
    pub len: f32,
    pub width: f32,
    pub height: f32,
    /// z of the front bumper (negative) and rear bumper (positive).
    pub front: f32,
    pub rear: f32,
    pub axles: Vec<Axle>,
    pub wheel_r: f32,
    pub wheel_w: f32,
    /// Distance between the two wheels of a twin pair.
    pub dual_gap: f32,
    pub mass: f32,
    /// Centre of mass in design coordinates.
    pub com: V3,
    /// Effective wheelbase for steering geometry (front axle to rear group centre).
    pub wheelbase: f32,
    pub rear_z: f32,
    /// Maximum steering angle of the virtual centre wheel (rad).
    pub max_steer: f32,
    /// Steering wheel rotation at full lock (rad).
    pub wheel_lock: f32,
    pub drive_force: f32,
    pub power: f32,
    pub creep_force: f32,
    pub creep_speed: f32,
    pub brake_force: f32,
    pub drag: f32,
    pub susp_freq: f32,
    pub susp_damp: f32,
    pub susp_bump: f32,
    pub eye: V3,
    /// Steering wheel centre, column angle above horizontal (rad), rim radius.
    pub steer_pos: V3,
    pub steer_tilt: f32,
    pub steer_r: f32,
    /// Mirror camera positions: centre (or reversing camera), left, right.
    pub mirrors: [V3; 3],
    pub paint: [f32; 3],
    pub hybrid: bool,
    /// Battery electric: no engine, the motor is silent at rest and always drives.
    pub electric: bool,
    pub idle_rpm: f32,
    pub max_rpm: f32,
    pub seats: u8,
    /// Emergency vehicle with warning lights and a siren.
    pub beacon: bool,
    /// The body colour can be chosen (not for liveried vehicles).
    pub paintable: bool,
    pub air: Option<Air>,
}

impl Spec {
    pub fn half_width(&self) -> f32 {
        self.width * 0.5
    }
    /// Minimum turning radius measured at the outer front wheel.
    pub fn turn_radius(&self) -> f32 {
        let r_rear = self.wheelbase / self.max_steer.tan();
        let t = self.axles[0].track * 0.5;
        ((r_rear + t) * (r_rear + t) + self.wheelbase * self.wheelbase).sqrt()
    }
}

fn steer_for_radius(turn_r: f32, wb: f32, track: f32) -> f32 {
    let r_rear = (turn_r * turn_r - wb * wb).sqrt() - track * 0.5;
    (wb / r_rear).atan()
}

pub fn specs() -> Vec<Spec> {
    let mut v = Vec::new();
    // --- Hybrid liftback.
    {
        let wb = 2.75;
        let track = 1.56;
        v.push(Spec {
            key: "hybrid",
            class: Class::Car,
            body: Body::Hatch,
            len: 4.6,
            width: 1.78,
            height: 1.43,
            front: -2.355,
            rear: 2.245,
            axles: vec![
                Axle { z: -wb * 0.5, track, steer: true, drive: true, dual: false, brake: 0.66, pbrake: false },
                Axle { z: wb * 0.5, track, steer: false, drive: false, dual: false, brake: 0.34, pbrake: true },
            ],
            wheel_r: 0.339,
            wheel_w: 0.195,
            dual_gap: 0.0,
            mass: 1400.0,
            com: v3(0.0, 0.54, -0.22),
            wheelbase: wb,
            rear_z: wb * 0.5,
            max_steer: steer_for_radius(5.0, wb, track),
            wheel_lock: 2.7 * PI,
            drive_force: 5600.0,
            power: 90_000.0,
            creep_force: 950.0,
            creep_speed: 2.3,
            brake_force: 13_800.0,
            drag: 0.38,
            susp_freq: 1.45,
            susp_damp: 0.55,
            susp_bump: 0.085,
            eye: v3(0.37, 1.15, -0.075),
            steer_pos: v3(0.37, 0.905, -0.61),
            steer_tilt: 24.0 * DEG,
            steer_r: 0.178,
            mirrors: [v3(0.0, 1.272, -0.405), v3(-0.93, 1.04, -0.525), v3(0.93, 1.04, -0.525)],
            paint: [0.92, 0.93, 0.95],
            hybrid: true,
            electric: false,
            idle_rpm: 1000.0,
            max_rpm: 5200.0,
            seats: 5,
            beacon: false,
            paintable: true,
            air: None,
        });
    }
    // --- Kei tall wagon.
    {
        let wb = 2.52;
        let track = 1.3;
        v.push(Spec {
            key: "kei",
            class: Class::Car,
            body: Body::Kei,
            len: 3.395,
            width: 1.475,
            height: 1.78,
            front: -1.7,
            rear: 1.695,
            axles: vec![
                Axle { z: -wb * 0.5, track, steer: true, drive: true, dual: false, brake: 0.68, pbrake: false },
                Axle { z: wb * 0.5, track, steer: false, drive: false, dual: false, brake: 0.32, pbrake: true },
            ],
            wheel_r: 0.277,
            wheel_w: 0.155,
            dual_gap: 0.0,
            mass: 930.0,
            com: v3(0.0, 0.6, -0.2),
            wheelbase: wb,
            rear_z: wb * 0.5,
            max_steer: steer_for_radius(4.5, wb, track),
            wheel_lock: 3.2 * PI,
            drive_force: 3300.0,
            power: 43_000.0,
            creep_force: 620.0,
            creep_speed: 2.2,
            brake_force: 8_800.0,
            drag: 0.42,
            susp_freq: 1.5,
            susp_damp: 0.5,
            susp_bump: 0.08,
            eye: v3(0.33, 1.3, 0.2),
            steer_pos: v3(0.33, 1.0, -0.42),
            steer_tilt: 35.0 * DEG,
            steer_r: 0.175,
            mirrors: [v3(0.0, 1.565, -0.6), v3(-0.787, 1.232, -0.595), v3(0.787, 1.232, -0.595)],
            paint: [0.98, 0.83, 0.3],
            hybrid: false,
            electric: false,
            idle_rpm: 850.0,
            max_rpm: 6500.0,
            seats: 4,
            beacon: false,
            paintable: true,
            air: None,
        });
    }
    // --- Medium truck (4 t class).
    {
        let front = -3.55;
        let fa = front + 1.15;
        let ra = fa + 4.35;
        let wb = ra - fa;
        let track = 1.74;
        v.push(Spec {
            key: "truck_m",
            class: Class::Large,
            body: Body::TruckMid,
            len: 8.2,
            width: 2.3,
            height: 3.15,
            front,
            rear: front + 8.2,
            axles: vec![
                Axle { z: fa, track, steer: true, drive: false, dual: false, brake: 0.5, pbrake: false },
                Axle { z: ra, track: 1.925, steer: false, drive: true, dual: true, brake: 0.5, pbrake: true },
            ],
            wheel_r: 0.41,
            wheel_w: 0.235,
            dual_gap: 0.265,
            mass: 4800.0,
            com: v3(0.0, 1.0, (fa + ra) * 0.5 - 0.35),
            wheelbase: wb,
            rear_z: ra,
            max_steer: steer_for_radius(7.4, wb, track),
            wheel_lock: 4.0 * PI,
            drive_force: 9000.0,
            power: 154_000.0,
            creep_force: 2600.0,
            creep_speed: 2.0,
            brake_force: 40_000.0,
            drag: 2.4,
            susp_freq: 1.7,
            susp_damp: 0.6,
            susp_bump: 0.09,
            eye: v3(0.545, 2.15, fa + 0.15),
            steer_pos: v3(0.545, 1.785, fa - 0.35),
            steer_tilt: 60.0 * DEG,
            steer_r: 0.243,
            mirrors: [v3(0.0, 2.6, front + 8.1), v3(-1.462, 2.165, fa - 0.736), v3(1.462, 2.165, fa - 0.736)],
            paint: [0.2, 0.52, 0.86],
            hybrid: false,
            electric: false,
            idle_rpm: 650.0,
            max_rpm: 3000.0,
            seats: 3,
            beacon: false,
            paintable: true,
            air: None,
        });
    }
    // --- Large truck (12 m, three axles).
    {
        let front = -5.2;
        let fa = front + 1.4;
        let ra = fa + 7.2;
        let track = 2.05;
        v.push(Spec {
            key: "truck_l",
            class: Class::Large,
            body: Body::TruckLarge,
            len: 11.95,
            width: 2.49,
            height: 3.75,
            front,
            rear: front + 11.95,
            axles: vec![
                Axle { z: fa, track, steer: true, drive: false, dual: false, brake: 0.36, pbrake: false },
                Axle { z: ra - 0.66, track: 2.17, steer: false, drive: true, dual: true, brake: 0.32, pbrake: true },
                Axle { z: ra + 0.66, track: 2.17, steer: false, drive: false, dual: true, brake: 0.32, pbrake: true },
            ],
            wheel_r: 0.5,
            wheel_w: 0.28,
            dual_gap: 0.31,
            mass: 9800.0,
            com: v3(0.0, 1.22, (fa + ra) * 0.5 - 0.7),
            wheelbase: 7.2,
            rear_z: ra,
            max_steer: steer_for_radius(10.4, 7.2, track),
            wheel_lock: 5.0 * PI,
            drive_force: 17_000.0,
            power: 280_000.0,
            creep_force: 5200.0,
            creep_speed: 1.9,
            brake_force: 80_000.0,
            drag: 3.4,
            susp_freq: 1.75,
            susp_damp: 0.62,
            susp_bump: 0.1,
            eye: v3(0.52, 2.46, fa - 0.1),
            steer_pos: v3(0.52, 1.975, fa - 0.495),
            steer_tilt: 63.0 * DEG,
            steer_r: 0.235,
            mirrors: [v3(0.0, 3.2, front + 11.85), v3(-1.52, 2.635, fa - 1.08), v3(1.52, 2.635, fa - 1.08)],
            paint: [0.95, 0.95, 0.93],
            hybrid: false,
            electric: false,
            idle_rpm: 550.0,
            max_rpm: 2400.0,
            seats: 2,
            beacon: false,
            paintable: true,
            air: None,
        });
    }
    // --- Large bus.
    {
        let front = -5.25;
        let fa = front + 2.3;
        let ra = fa + 5.3;
        let track = 2.06;
        v.push(Spec {
            key: "bus",
            class: Class::Large,
            body: Body::Bus,
            len: 10.5,
            width: 2.49,
            height: 3.05,
            front,
            rear: front + 10.5,
            axles: vec![
                Axle { z: fa, track, steer: true, drive: false, dual: false, brake: 0.45, pbrake: false },
                Axle { z: ra, track: 2.14, steer: false, drive: true, dual: true, brake: 0.55, pbrake: true },
            ],
            wheel_r: 0.48,
            wheel_w: 0.27,
            dual_gap: 0.3,
            mass: 9600.0,
            com: v3(0.0, 1.15, (fa + ra) * 0.5 + 0.6),
            wheelbase: 5.3,
            rear_z: ra,
            max_steer: steer_for_radius(8.9, 5.3, track),
            wheel_lock: 4.6 * PI,
            drive_force: 15_000.0,
            power: 190_000.0,
            creep_force: 5000.0,
            creep_speed: 1.9,
            brake_force: 76_000.0,
            drag: 3.0,
            susp_freq: 1.5,
            susp_damp: 0.6,
            susp_bump: 0.1,
            eye: v3(0.7, 1.93, front + 1.1),
            steer_pos: v3(0.7, 1.36, front + 0.7),
            steer_tilt: 65.0 * DEG,
            steer_r: 0.268,
            mirrors: [v3(0.0, 2.6, front + 10.4), v3(-1.399, 2.06, front - 0.459), v3(1.445, 2.03, front + 0.021)],
            paint: [0.96, 0.96, 0.94],
            hybrid: false,
            electric: false,
            idle_rpm: 600.0,
            max_rpm: 2500.0,
            seats: 30,
            beacon: false,
            paintable: true,
            air: None,
        });
    }
    // --- Large minivan.
    {
        let wb = 3.0;
        v.push(Spec {
            key: "minivan",
            class: Class::Car,
            body: Body::Kei,
            len: 4.995,
            width: 1.85,
            height: 1.935,
            front: -2.45,
            rear: 2.545,
            axles: vec![
                Axle { z: -wb * 0.5, track: 1.6, steer: true, drive: true, dual: false, brake: 0.64, pbrake: false },
                Axle { z: wb * 0.5, track: 1.61, steer: false, drive: false, dual: false, brake: 0.36, pbrake: true },
            ],
            wheel_r: 0.364,
            wheel_w: 0.225,
            dual_gap: 0.0,
            mass: 2180.0,
            com: v3(0.0, 0.68, -0.18),
            wheelbase: wb,
            rear_z: wb * 0.5,
            max_steer: steer_for_radius(5.9, wb, 1.6),
            wheel_lock: 2.9 * PI,
            drive_force: 7400.0,
            power: 140_000.0,
            creep_force: 1400.0,
            creep_speed: 2.2,
            brake_force: 21_000.0,
            drag: 0.62,
            susp_freq: 1.35,
            susp_damp: 0.55,
            susp_bump: 0.09,
            eye: v3(0.37, 1.43, -0.16),
            steer_pos: v3(0.37, 1.085, -0.66),
            steer_tilt: 24.0 * DEG,
            steer_r: 0.2,
            mirrors: [v3(0.0, 1.685, -0.735), v3(-1.014, 1.318, -0.729), v3(1.014, 1.318, -0.729)],
            paint: [0.93, 0.93, 0.92],
            hybrid: true,
            electric: false,
            idle_rpm: 950.0,
            max_rpm: 5600.0,
            seats: 7,
            beacon: false,
            paintable: true,
            air: None,
        });
    }
    // --- Police patrol car (sedan).
    {
        let wb = 2.92;
        let track = 1.544;
        v.push(Spec {
            key: "police",
            class: Class::Car,
            body: Body::Hatch,
            len: 4.907,
            width: 1.84,
            height: 1.74,
            front: -2.361,
            rear: 2.546,
            axles: vec![
                Axle { z: -wb * 0.5, track, steer: true, drive: false, dual: false, brake: 0.62, pbrake: false },
                Axle { z: wb * 0.5, track, steer: false, drive: true, dual: false, brake: 0.38, pbrake: true },
            ],
            wheel_r: 0.334,
            wheel_w: 0.216,
            dual_gap: 0.0,
            mass: 1760.0,
            com: v3(0.0, 0.56, -0.12),
            wheelbase: wb,
            rear_z: wb * 0.5,
            max_steer: steer_for_radius(5.3, wb, track),
            wheel_lock: 2.8 * PI,
            drive_force: 8200.0,
            power: 180_000.0,
            creep_force: 1150.0,
            creep_speed: 2.3,
            brake_force: 18_000.0,
            drag: 0.42,
            susp_freq: 1.5,
            susp_damp: 0.58,
            susp_bump: 0.085,
            eye: v3(0.37, 1.16, 0.22),
            steer_pos: v3(0.37, 0.92, -0.33),
            steer_tilt: 24.0 * DEG,
            steer_r: 0.185,
            mirrors: [v3(0.0, 1.325, -0.31), v3(-1.01, 1.035, -0.62), v3(1.01, 1.035, -0.62)],
            paint: [1.0, 1.0, 1.0],
            hybrid: false,
            electric: false,
            idle_rpm: 750.0,
            max_rpm: 6200.0,
            seats: 5,
            beacon: true,
            paintable: false,
            air: None,
        });
    }
    // --- Fire engine (pumper).
    {
        let wb = 2.82;
        let track = 1.55;
        let front = -2.711;
        v.push(Spec {
            key: "fire",
            class: Class::Large,
            body: Body::TruckMid,
            len: 6.013,
            width: 2.2,
            height: 3.04,
            front,
            rear: front + 6.013,
            axles: vec![
                Axle { z: -wb * 0.5, track, steer: true, drive: false, dual: false, brake: 0.5, pbrake: false },
                Axle { z: wb * 0.5, track: 1.63, steer: false, drive: true, dual: true, brake: 0.5, pbrake: true },
            ],
            wheel_r: 0.385,
            wheel_w: 0.21,
            dual_gap: 0.24,
            mass: 7200.0,
            com: v3(0.0, 1.08, 0.12),
            wheelbase: wb,
            rear_z: wb * 0.5,
            max_steer: steer_for_radius(6.1, wb, track),
            wheel_lock: 3.8 * PI,
            drive_force: 12_500.0,
            power: 180_000.0,
            creep_force: 3600.0,
            creep_speed: 2.0,
            brake_force: 58_000.0,
            drag: 2.2,
            susp_freq: 1.7,
            susp_damp: 0.6,
            susp_bump: 0.09,
            eye: v3(0.52, 1.84, -1.58),
            steer_pos: v3(0.52, 1.64, -2.12),
            steer_tilt: 48.0 * DEG,
            steer_r: 0.22,
            mirrors: [v3(0.0, 2.6, 2.6), v3(-1.19, 1.53, -2.44), v3(1.19, 1.53, -2.44)],
            paint: [1.0, 1.0, 1.0],
            hybrid: false,
            electric: false,
            idle_rpm: 650.0,
            max_rpm: 3000.0,
            seats: 5,
            beacon: true,
            paintable: false,
            air: None,
        });
    }
    // --- Tandem-rotor transport helicopter.
    {
        let front = -7.87;
        v.push(Spec {
            key: "heli",
            class: Class::Air,
            body: Body::Heli,
            len: 15.74,
            width: 3.74,
            height: 5.8,
            front,
            rear: front + 15.74,
            axles: vec![
                Axle { z: -2.4, track: 2.8, steer: false, drive: false, dual: false, brake: 0.5, pbrake: true },
                Axle { z: 4.45, track: 2.6, steer: false, drive: false, dual: false, brake: 0.5, pbrake: true },
            ],
            wheel_r: 0.32,
            wheel_w: 0.2,
            dual_gap: 0.0,
            mass: 12_000.0,
            com: v3(0.0, 2.1, 0.4),
            wheelbase: 6.85,
            rear_z: 4.45,
            max_steer: 0.6,
            wheel_lock: PI,
            drive_force: 0.0,
            power: 5_400_000.0,
            creep_force: 0.0,
            creep_speed: 0.0,
            brake_force: 90_000.0,
            drag: 4.0,
            susp_freq: 1.6,
            susp_damp: 0.7,
            susp_bump: 0.2,
            eye: v3(0.6, 2.35, -6.0),
            steer_pos: v3(0.6, 1.7, -6.6),
            steer_tilt: 70.0 * DEG,
            steer_r: 0.1,
            mirrors: [v3(0.0, 2.6, front + 15.6), v3(-1.9, 2.2, -5.0), v3(1.9, 2.2, -5.0)],
            paint: [1.0, 1.0, 1.0],
            hybrid: false,
            electric: false,
            idle_rpm: 0.0,
            max_rpm: 225.0,
            seats: 55,
            beacon: false,
            paintable: false,
            air: Some(Air {
                rotors: [(v3(0.0, 4.5, -5.75), 0.0873, 1.0, 0.0), (v3(0.0, 5.6, 6.15), 0.0436, -1.0, PI / 3.0)],
                rotor_r: 9.15,
                rotor_speed: 23.6,
                max_speed: 34.0,
                max_climb: 9.0,
                ceiling: 110.0,
            }),
        });
    }
    // --- Small battery-electric city bus (low floor, about 7 m).
    {
        let front = -3.495;
        let fa = front + 1.35;
        let ra = fa + 4.4;
        let track = 1.9;
        v.push(Spec {
            key: "evbus",
            class: Class::Large,
            body: Body::Bus,
            len: 6.99,
            width: 2.3,
            height: 3.1,
            front,
            rear: front + 6.99,
            axles: vec![
                Axle { z: fa, track, steer: true, drive: false, dual: false, brake: 0.48, pbrake: false },
                Axle { z: ra, track: 1.75, steer: false, drive: true, dual: false, brake: 0.52, pbrake: true },
            ],
            wheel_r: 0.37,
            wheel_w: 0.22,
            dual_gap: 0.0,
            mass: 7200.0,
            com: v3(0.0, 0.95, (fa + ra) * 0.5 + 0.3),
            wheelbase: 4.4,
            rear_z: ra,
            max_steer: steer_for_radius(7.0, 4.4, track),
            wheel_lock: 4.2 * PI,
            drive_force: 16_000.0,
            power: 135_000.0,
            creep_force: 3200.0,
            creep_speed: 1.7,
            brake_force: 58_000.0,
            drag: 2.4,
            susp_freq: 1.5,
            susp_damp: 0.6,
            susp_bump: 0.1,
            eye: v3(0.62, 1.95, front + 0.95),
            steer_pos: v3(0.62, 1.35, front + 0.55),
            steer_tilt: 60.0 * DEG,
            steer_r: 0.25,
            mirrors: [v3(0.0, 2.7, front + 6.9), v3(-1.3, 2.05, front - 0.35), v3(1.33, 2.0, front + 0.05)],
            paint: [1.0, 1.0, 1.0],
            hybrid: false,
            electric: true,
            idle_rpm: 0.0,
            max_rpm: 12_000.0,
            seats: 29,
            beacon: false,
            paintable: false,
            air: None,
        });
    }
    v
}

// ------------------------------------------------------------------ lofted bodies

/// Body cross-section station.
#[derive(Clone, Copy, Debug)]
struct St {
    z: f32,
    /// Bottom, shoulder (belt line) and top heights.
    yb: f32,
    ys: f32,
    yt: f32,
    /// Half widths at the shoulder and at the top.
    hw: f32,
    tw: f32,
    /// Material of the top surface until the next station: 0 paint, 1 glass, 2 trim.
    top: u8,
    /// Material of the greenhouse side until the next station: 0 paint, 1 glass.
    side: u8,
}

const fn st(z: f32, yb: f32, ys: f32, yt: f32, hw: f32, tw: f32, top: u8, side: u8) -> St {
    St { z, yb, ys, yt, hw, tw, top, side }
}

const RING: usize = 9;
const WHITE: u32 = rgb(255, 255, 255);
const TRIM: u32 = rgb(28, 29, 32);
const GLASS: u32 = rgba(26, 40, 52, 150);

fn ring(s: &St, bulge: f32) -> [(f32, f32); RING] {
    let cabin = s.yt - s.ys;
    let rr = (cabin * 0.18).min(0.09).max(0.012);
    let mid = (s.ys + s.yb) * 0.5;
    [
        (0.0, s.yt),
        (s.tw * 0.6, s.yt - rr * 0.18),
        (s.tw, s.yt - rr),
        (s.hw * 0.985, s.ys + 0.015),
        (s.hw, s.ys - 0.05),
        (s.hw + bulge, mid),
        (s.hw * 0.985, s.yb + 0.13),
        (s.hw * 0.93, s.yb + 0.01),
        (0.0, s.yb),
    ]
}

fn interp(a: &St, b: &St, z: f32) -> St {
    let t = if (b.z - a.z).abs() < 1e-6 { 0.0 } else { (z - a.z) / (b.z - a.z) };
    St {
        z,
        yb: lerp(a.yb, b.yb, t),
        ys: lerp(a.ys, b.ys, t),
        yt: lerp(a.yt, b.yt, t),
        hw: lerp(a.hw, b.hw, t),
        tw: lerp(a.tw, b.tw, t),
        top: a.top,
        side: a.side,
    }
}

/// Insert stations around each wheel so the lower body forms round wheel arches.
fn with_arches(base: &[St], axles: &[(f32, f32)]) -> Vec<St> {
    let mut zs: Vec<f32> = base.iter().map(|s| s.z).collect();
    for &(za, r) in axles {
        let a = r * 1.2;
        for k in [-1.0f32, -0.86, -0.62, -0.32, 0.0, 0.32, 0.62, 0.86, 1.0] {
            zs.push(za + a * k);
        }
    }
    zs.sort_by(|a, b| a.partial_cmp(b).unwrap());
    zs.dedup_by(|a, b| (*a - *b).abs() < 0.012);
    let (z0, z1) = (base[0].z, base[base.len() - 1].z);
    let mut out = Vec::new();
    for z in zs {
        if z < z0 - 1e-4 || z > z1 + 1e-4 {
            continue;
        }
        let mut i = 0;
        while i + 2 < base.len() && base[i + 1].z <= z {
            i += 1;
        }
        let mut s = interp(&base[i], &base[i + 1], z);
        for &(za, r) in axles {
            let a = r * 1.2;
            let d = z - za;
            if d.abs() < a {
                let arch = r + (a * a - d * d).max(0.0).sqrt();
                s.yb = s.yb.max(arch.min(s.ys - 0.08));
            }
        }
        out.push(s);
    }
    out
}

/// Loft the stations into a painted shell plus glazing.
fn loft(stations: &[St], bulge: f32, body: &mut Mesh, glass: &mut Mesh) {
    let paint = mat(0.32, 0.25, 0.0, kind::PAINT);
    let trim = mat(0.7, 0.0, 0.0, kind::PLAIN);
    let gl = mat(0.08, 0.0, 0.0, kind::GLASS);
    let n = stations.len();
    let pt = |s: &St, r: &[(f32, f32); RING], k: usize, sx: f32| v3(r[k].0 * sx, r[k].1, s.z);
    for i in 0..n - 1 {
        let (a, b) = (&stations[i], &stations[i + 1]);
        let (ra, rb) = (ring(a, bulge), ring(b, bulge));
        let cabin = (a.yt - a.ys).max(b.yt - b.ys) > 0.22;
        for k in 0..RING - 1 {
            // (target mesh is glass?, colour, material)
            let (is_glass, col, m) = match k {
                0 | 1 => match a.top {
                    1 => (true, GLASS, gl),
                    2 => (false, TRIM, trim),
                    _ => (false, WHITE, paint),
                },
                2 => {
                    if a.side == 1 && cabin {
                        (true, GLASS, gl)
                    } else {
                        (false, WHITE, paint)
                    }
                }
                6 | 7 => (false, TRIM, trim),
                _ => (false, WHITE, paint),
            };
            for sx in [1.0f32, -1.0] {
                let (p0, p1, p2, p3) = (pt(a, &ra, k, sx), pt(b, &rb, k, sx), pt(b, &rb, k + 1, sx), pt(a, &ra, k + 1, sx));
                let target: &mut Mesh = if is_glass { &mut *glass } else { &mut *body };
                if sx > 0.0 {
                    target.quad(p0, p1, p2, p3, col, m);
                } else {
                    target.quad(p0, p3, p2, p1, col, m);
                }
            }
        }
        // Windscreen with glazed sides (quarter windows): a slim A-pillar along the edge,
        // set just inside the glass.
        if a.top == 1 && a.side == 1 && cabin {
            let toward = |p: V3, q: V3, d: f32| p + (q - p).norm() * d;
            for sx in [1.0f32, -1.0] {
                let nudge = v3(-sx * 0.005, -0.005, 0.0);
                let (a1, a2, a3) = (pt(a, &ra, 1, sx), pt(a, &ra, 2, sx), pt(a, &ra, 3, sx));
                let (b1, b2, b3) = (pt(b, &rb, 1, sx), pt(b, &rb, 2, sx), pt(b, &rb, 3, sx));
                let (ea, eb) = (a2 + nudge, b2 + nudge);
                body.quad(toward(a2, a1, 0.03) + nudge, toward(b2, b1, 0.03) + nudge, eb, ea, TRIM, trim);
                body.quad(ea, eb, toward(b2, b3, 0.04) + nudge, toward(a2, a3, 0.04) + nudge, TRIM, trim);
            }
        }
    }
    // End caps.
    for (idx, front) in [(0usize, true), (n - 1, false)] {
        let s = &stations[idx];
        let r = ring(s, bulge);
        let c = v3(0.0, (s.yt + s.yb) * 0.5, s.z);
        for k in 0..RING - 1 {
            let (col, m) = if k >= 5 { (TRIM, trim) } else { (WHITE, paint) };
            for sx in [1.0f32, -1.0] {
                let (p0, p1) = (pt(s, &r, k, sx), pt(s, &r, k + 1, sx));
                if (sx > 0.0) == front {
                    body.tri(c, p0, p1, col, m);
                } else {
                    body.tri(c, p1, p0, col, m);
                }
            }
        }
    }
}

fn lamp(m: &mut Mesh, c: V3, h: V3, col: u32, ch: u32) {
    m.box_mm(c - h, c + h, col, mat(0.25, 0.0, 1.0, kind::LAMP0 + ch));
}

pub const CH_BRAKE: u32 = 0;
pub const CH_TURN_L: u32 = 1;
pub const CH_TURN_R: u32 = 2;
pub const CH_HEAD: u32 = 3;
pub const CH_REVERSE: u32 = 4;
pub const CH_DASH: u32 = 6;

const RED: u32 = rgb(240, 36, 30);
const AMBER: u32 = rgb(255, 170, 30);
const LAMP_WHITE: u32 = rgb(255, 250, 235);

/// Mirror face quad facing +Z (rearwards). `idx`: 0 centre, 1 left, 2 right.
fn mirror_face(m: &mut Mesh, c: V3, hw: f32, hh: f32, idx: u8, yaw: f32) {
    let f = M4::from_rt(Quat::from_yaw(yaw), c);
    // Seen from behind (viewer looks towards -Z), the viewer's left is -X.
    let p = [f.point(v3(-hw, -hh, 0.0)), f.point(v3(hw, -hh, 0.0)), f.point(v3(hw, hh, 0.0)), f.point(v3(-hw, hh, 0.0))];
    let c4 = [uv_col(0.0, 1.0, idx), uv_col(1.0, 1.0, idx), uv_col(1.0, 0.0, idx), uv_col(0.0, 0.0, idx)];
    m.quad_c(p, c4, mat(0.05, 1.0, 0.0, kind::MIRROR));
}

fn side_mirror(m: &mut Mesh, c: V3, side: f32, hw: f32, hh: f32, depth: f32, idx: u8, paint: bool) {
    let (col, mt) = if paint { (WHITE, mat(0.32, 0.25, 0.0, kind::PAINT)) } else { (TRIM, mat(0.6, 0.0, 0.0, kind::PLAIN)) };
    m.box_mm(v3(c.x - hw - 0.012, c.y - hh - 0.012, c.z - depth), v3(c.x + hw + 0.012, c.y + hh + 0.012, c.z - 0.004), col, mt);
    mirror_face(m, c, hw, hh, idx, side * 6.0 * DEG);
}

fn seat(m: &mut Mesh, x: f32, y: f32, z: f32, w: f32, col: u32) {
    let mt = mat(0.9, 0.0, 0.0, kind::PLAIN);
    m.box_mm(v3(x - w, y - 0.12, z - 0.26), v3(x + w, y, z + 0.26), col, mt);
    let back = M4::from_rt(Quat::axis_angle(v3(1.0, 0.0, 0.0), -16.0 * DEG), v3(x, y + 0.3, z + 0.3));
    m.boxm(&back, v3(w, 0.33, 0.06), col, mt);
    m.boxm(&M4::from_rt(Quat::axis_angle(v3(1.0, 0.0, 0.0), -16.0 * DEG), v3(x, y + 0.72, z + 0.42)), v3(w * 0.55, 0.1, 0.05), col, mt);
}

fn dashboard(m: &mut Mesh, s: &Spec, half: f32, y_top: f32, z_front: f32, depth: f32) {
    let dark = rgb(74, 77, 84);
    let mt = mat(0.85, 0.0, 0.0, kind::PLAIN);
    m.box_mm(v3(-half, y_top - 0.34, z_front), v3(half, y_top, z_front + depth), dark, mt);
    // Instrument binnacle in front of the driver.
    let bx = s.steer_pos.x;
    m.box_mm(v3(bx - 0.2, y_top, z_front + depth - 0.2), v3(bx + 0.2, y_top + 0.09, z_front + depth - 0.02), rgb(58, 60, 66), mt);
    // Glowing gauge panel (faces the driver).
    let gz = z_front + depth - 0.018;
    m.quad(v3(bx - 0.16, y_top + 0.012, gz), v3(bx + 0.16, y_top + 0.012, gz), v3(bx + 0.16, y_top + 0.078, gz), v3(bx - 0.16, y_top + 0.078, gz), rgb(40, 110, 150), mat(0.3, 0.0, 0.03, kind::LAMP0 + CH_DASH));
    // Centre display.
    m.quad(v3(-0.13, y_top - 0.15, z_front + depth + 0.004), v3(0.13, y_top - 0.15, z_front + depth + 0.004), v3(0.13, y_top - 0.02, z_front + depth + 0.004), v3(-0.13, y_top - 0.02, z_front + depth + 0.004), rgb(36, 84, 140), mat(0.3, 0.0, 0.02, kind::LAMP0 + CH_DASH));
    // Steering column.
    let t = s.steer_tilt;
    let col_m = M4::from_rt(Quat::axis_angle(v3(1.0, 0.0, 0.0), 90.0 * DEG - t), s.steer_pos);
    m.frustum(&col_m.mul(&M4::translate(v3(0.0, -0.42, 0.0))), 0.035, 0.035, 0.42, 8, rgb(52, 54, 60), mt, false);
}

fn plate(m: &mut Mesh, c: V3, cell: u8, hw: f32, hh: f32, facing_front: bool) {
    // Front plates face -Z; rear plates face +Z.
    let p = if facing_front {
        [v3(c.x + hw, c.y - hh, c.z), v3(c.x - hw, c.y - hh, c.z), v3(c.x - hw, c.y + hh, c.z), v3(c.x + hw, c.y + hh, c.z)]
    } else {
        [v3(c.x - hw, c.y - hh, c.z), v3(c.x + hw, c.y - hh, c.z), v3(c.x + hw, c.y + hh, c.z), v3(c.x - hw, c.y + hh, c.z)]
    };
    atlas_quad(m, p, cell, 0.5);
}

pub struct VehicleMesh {
    pub body: Mesh,
    pub glass: Mesh,
    pub wheel: Mesh,
    pub steering: Mesh,
}

fn axle_list(s: &Spec) -> Vec<(f32, f32)> {
    s.axles.iter().map(|a| (a.z, s.wheel_r)).collect()
}

fn build_hatch(s: &Spec, body: &mut Mesh, glass: &mut Mesh) {
    let (f, r) = (s.front, s.rear);
    let base = [
        st(f, 0.40, 0.56, 0.60, 0.56, 0.5, 0, 0),
        st(f + 0.09, 0.22, 0.60, 0.67, 0.78, 0.70, 0, 0),
        st(f + 0.32, 0.17, 0.66, 0.75, 0.865, 0.79, 0, 0),
        st(f + 0.95, 0.16, 0.74, 0.86, 0.888, 0.81, 0, 0),
        st(f + 1.12, 0.16, 0.82, 0.955, 0.89, 0.80, 1, 1),
        st(f + 2.0, 0.16, 0.86, 1.395, 0.89, 0.60, 0, 1),
        st(f + 2.92, 0.16, 0.87, 1.43, 0.89, 0.605, 0, 0),
        st(f + 3.0, 0.16, 0.87, 1.43, 0.89, 0.605, 0, 1),
        st(f + 3.7, 0.16, 0.89, 1.36, 0.89, 0.59, 1, 0),
        st(f + 4.24, 0.2, 0.93, 1.06, 0.87, 0.6, 0, 0),
        st(r - 0.08, 0.24, 0.9, 0.98, 0.82, 0.6, 0, 0),
        st(r, 0.4, 0.8, 0.9, 0.68, 0.54, 0, 0),
    ];
    let sts = with_arches(&base, &axle_list(s));
    loft(&sts, 0.012, body, glass);
    let trim = mat(0.7, 0.0, 0.0, kind::PLAIN);
    // Front: head lamps, indicators, grille, plates.
    for sx in [-1.0f32, 1.0] {
        lamp(body, v3(sx * 0.6, 0.675, f + 0.2), v3(0.17, 0.045, 0.1), LAMP_WHITE, CH_HEAD);
        lamp(body, v3(sx * 0.79, 0.655, f + 0.33), v3(0.05, 0.04, 0.08), AMBER, if sx < 0.0 { CH_TURN_L } else { CH_TURN_R });
        lamp(body, v3(sx * 0.66, 0.9, r - 0.06), v3(0.17, 0.05, 0.05), RED, CH_BRAKE);
        lamp(body, v3(sx * 0.8, 0.88, r - 0.14), v3(0.04, 0.05, 0.07), AMBER, if sx < 0.0 { CH_TURN_L } else { CH_TURN_R });
        lamp(body, v3(sx * 0.42, 0.9, r - 0.03), v3(0.06, 0.035, 0.03), LAMP_WHITE, CH_REVERSE);
        // Door mirrors.
        let mp = s.mirrors[if sx < 0.0 { 1 } else { 2 }];
        body.box_mm(v3(mp.x.min(sx * 0.86), mp.y - 0.03, mp.z - 0.07), v3(mp.x.max(sx * 0.86), mp.y + 0.02, mp.z - 0.01), TRIM, trim);
        side_mirror(body, mp, sx, 0.095, 0.06, 0.09, if sx < 0.0 { 1 } else { 2 }, true);
    }
    lamp(body, v3(0.0, 1.34, f + 3.74), v3(0.2, 0.012, 0.012), RED, CH_BRAKE);
    body.box_mm(v3(-0.5, 0.26, f - 0.012), v3(0.5, 0.42, f + 0.1), TRIM, trim);
    plate(body, v3(0.0, 0.5, f - 0.004), 6, 0.165, 0.0825, true);
    plate(body, v3(0.0, 0.62, r + 0.004), 6, 0.165, 0.0825, false);
    plate(body, v3(0.42, 0.52, f + 0.03), 5, 0.2, 0.1, true);
    plate(body, v3(-0.42, 0.66, r - 0.03), 5, 0.2, 0.1, false);
    // Interior.
    let floor = rgb(60, 62, 68);
    body.box_mm(v3(-0.84, 0.2, f + 1.0), v3(0.84, 0.3, r - 0.5), floor, trim);
    dashboard(body, s, 0.84, 0.94, f + 1.14, 0.78);
    let cloth = rgb(72, 74, 82);
    for sx in [-1.0f32, 1.0] {
        seat(body, sx * 0.37, 0.52, 0.22, 0.24, cloth);
    }
    seat(body, 0.0, 0.52, 1.1, 0.62, cloth);
    body.box_mm(v3(-0.1, 0.3, f + 1.9), v3(0.1, 0.62, 0.5), rgb(40, 41, 45), trim);
    // Inside rear-view mirror.
    let mp = s.mirrors[0];
    body.box_mm(v3(mp.x - 0.012, mp.y + 0.04, mp.z - 0.03), v3(mp.x + 0.012, mp.y + 0.1, mp.z - 0.008), TRIM, trim);
    side_mirror(body, mp, 0.0, 0.115, 0.032, 0.02, 0, false);
}

fn build_kei(s: &Spec, body: &mut Mesh, glass: &mut Mesh) {
    let (f, r) = (s.front, s.rear);
    // Drawn for the kei wagon; other tall wagons stretch the same sections.
    let (kx, ky, kz) = (s.width / 1.475, s.height / 1.78, s.len / 3.395);
    let kb = s.wheel_r / 0.275;
    let sec = |dz: f32, yb: f32, ys: f32, yt: f32, hw: f32, tw: f32, top: u8, side: u8| {
        let z = if dz >= 0.0 { f + dz * kz } else { r + dz * kz };
        st(z, yb * kb, ys * ky, yt * ky, hw * kx, tw * kx, top, side)
    };
    let base = [
        sec(0.0, 0.4, 0.62, 0.68, 0.56, 0.52, 0, 0),
        sec(0.06, 0.2, 0.7, 0.8, 0.7, 0.66, 0, 0),
        sec(0.3, 0.17, 0.82, 0.92, 0.735, 0.69, 0, 0),
        sec(0.72, 0.17, 0.9, 1.02, 0.737, 0.68, 1, 1),
        sec(1.22, 0.17, 0.92, 1.72, 0.737, 0.62, 0, 1),
        sec(1.9, 0.17, 0.92, 1.78, 0.737, 0.63, 0, 0),
        sec(1.98, 0.17, 0.92, 1.78, 0.737, 0.63, 0, 1),
        sec(2.9, 0.17, 0.92, 1.77, 0.737, 0.63, 0, 0),
        sec(3.1, 0.17, 0.92, 1.75, 0.737, 0.63, 1, 0),
        sec(-0.07, 0.2, 0.95, 1.2, 0.73, 0.66, 0, 0),
        st(r, 0.4 * kb, 0.8 * ky, 1.0 * ky, 0.66 * kx, 0.6 * kx, 0, 0),
    ];
    let sts = with_arches(&base, &axle_list(s));
    loft(&sts, 0.006, body, glass);
    let trim = mat(0.7, 0.0, 0.0, kind::PLAIN);
    for sx in [-1.0f32, 1.0] {
        lamp(body, v3(sx * 0.5 * kx, 0.8 * ky, f + 0.09 * kz), v3(0.13, 0.07, 0.06), LAMP_WHITE, CH_HEAD);
        lamp(body, v3(sx * 0.66 * kx, 0.66 * ky, f + 0.12 * kz), v3(0.045, 0.04, 0.06), AMBER, if sx < 0.0 { CH_TURN_L } else { CH_TURN_R });
        lamp(body, v3(sx * 0.66 * kx, 1.1 * ky, r - 0.07 * kz), v3(0.05, 0.2, 0.04), RED, CH_BRAKE);
        lamp(body, v3(sx * 0.66 * kx, 0.85 * ky, r - 0.05 * kz), v3(0.05, 0.04, 0.04), AMBER, if sx < 0.0 { CH_TURN_L } else { CH_TURN_R });
        lamp(body, v3(sx * 0.3 * kx, 0.6 * ky, r - 0.02 * kz), v3(0.05, 0.03, 0.03), LAMP_WHITE, CH_REVERSE);
        let mp = s.mirrors[if sx < 0.0 { 1 } else { 2 }];
        body.box_mm(v3(mp.x.min(sx * 0.72 * kx), mp.y - 0.03, mp.z - 0.06), v3(mp.x.max(sx * 0.72 * kx), mp.y + 0.02, mp.z - 0.01), TRIM, trim);
        side_mirror(body, mp, sx, 0.08, 0.075, 0.08, if sx < 0.0 { 1 } else { 2 }, true);
    }
    body.box_mm(v3(-0.42 * kx, 0.28 * kb, f - 0.01), v3(0.42 * kx, 0.44 * kb, f + 0.08), TRIM, trim);
    plate(body, v3(0.0, 0.56 * ky, f - 0.004), 6, 0.165, 0.0825, true);
    plate(body, v3(0.0, 0.7 * ky, r + 0.004), 6, 0.165, 0.0825, false);
    plate(body, v3(0.38 * kx, 0.6 * ky, f + 0.02), 5, 0.17, 0.085, true);
    plate(body, v3(-0.38 * kx, 0.52 * ky, r - 0.01), 5, 0.17, 0.085, false);
    body.box_mm(v3(-0.7 * kx, 0.2 * kb, f + 0.7 * kz), v3(0.7 * kx, 0.3 * kb, r - 0.3 * kz), rgb(60, 62, 68), trim);
    dashboard(body, s, 0.7 * kx, 1.05 * ky, f + 0.74 * kz, 0.4);
    let cloth = rgb(92, 84, 74);
    for sx in [-1.0f32, 1.0] {
        seat(body, sx * s.eye.x, 0.66 * ky, s.eye.z - 0.1, 0.22, cloth);
    }
    let mut z = s.eye.z + 0.85;
    while z < r - 0.6 {
        seat(body, 0.0, 0.66 * ky, z, 0.52 * kx, cloth);
        z += 0.95;
    }
    let mp = s.mirrors[0];
    body.box_mm(v3(mp.x - 0.012, mp.y + 0.04, mp.z - 0.03), v3(mp.x + 0.012, mp.y + 0.14, mp.z - 0.008), TRIM, trim);
    side_mirror(body, mp, 0.0, 0.105, 0.03, 0.02, 0, false);
}

/// Cab-over truck cab plus chassis and box body.
fn build_truck(s: &Spec, body: &mut Mesh, glass: &mut Mesh, large: bool) {
    let f = s.front;
    let hw = s.half_width();
    let (cab_len, belt, roof, floor) = if large { (2.25, 1.72, 3.02, 0.62) } else { (1.85, 1.46, 2.5, 0.52) };
    let cw = hw - 0.02;
    let base = [
        st(f, floor + 0.25, belt - 0.42, belt - 0.36, cw - 0.12, cw - 0.16, 0, 0),
        st(f + 0.07, floor, belt - 0.1, belt - 0.02, cw - 0.02, cw - 0.06, 1, 0),
        st(f + 0.34, floor, belt, roof - 0.12, cw, cw - 0.1, 0, 1),
        st(f + 0.5, floor, belt, roof, cw, cw - 0.09, 0, 1),
        st(f + cab_len * 0.62, floor, belt, roof, cw, cw - 0.09, 0, 0),
        st(f + cab_len - 0.05, floor, belt, roof, cw, cw - 0.09, 0, 0),
        st(f + cab_len, floor + 0.2, belt, roof - 0.06, cw - 0.06, cw - 0.14, 0, 0),
    ];
    let front_axle = [(s.axles[0].z, s.wheel_r)];
    let sts = with_arches(&base, &front_axle);
    loft(&sts, 0.0, body, glass);
    let trim = mat(0.7, 0.0, 0.0, kind::PLAIN);
    let metal = mat(0.5, 0.6, 0.0, kind::PLAIN);
    let dark = rgb(40, 42, 46);
    // Bumper, grille and lamps.
    body.box_mm(v3(-hw, floor - 0.18, f - 0.06), v3(hw, floor + 0.2, f + 0.22), rgb(52, 54, 58), trim);
    body.box_mm(v3(-cw + 0.3, floor + 0.3, f - 0.02), v3(cw - 0.3, belt - 0.5, f + 0.05), TRIM, trim);
    for sx in [-1.0f32, 1.0] {
        lamp(body, v3(sx * (hw - 0.28), floor + 0.04, f - 0.065), v3(0.17, 0.07, 0.02), LAMP_WHITE, CH_HEAD);
        lamp(body, v3(sx * (hw - 0.07), floor + 0.04, f - 0.04), v3(0.05, 0.07, 0.04), AMBER, if sx < 0.0 { CH_TURN_L } else { CH_TURN_R });
        // Steps.
        body.box_mm(v3(sx * hw - 0.12, floor - 0.2, f + 0.3), v3(sx * hw + 0.12, floor - 0.12, f + 0.75), dark, trim);
        // Mirrors on arms.
        let mp = s.mirrors[if sx < 0.0 { 1 } else { 2 }];
        let arm_x0 = (sx * cw).min(mp.x);
        let arm_x1 = (sx * cw).max(mp.x);
        body.box_mm(v3(arm_x0, mp.y + 0.2, mp.z - 0.05), v3(arm_x1, mp.y + 0.24, mp.z - 0.01), dark, trim);
        body.box_mm(v3(arm_x0, mp.y - 0.26, mp.z - 0.05), v3(arm_x1, mp.y - 0.22, mp.z - 0.01), dark, trim);
        side_mirror(body, mp, sx, 0.1, 0.2, 0.07, if sx < 0.0 { 1 } else { 2 }, false);
    }
    plate(body, v3(0.0, floor + 0.02, f - 0.064), 6, 0.22, 0.11, true);
    // Chassis frame.
    let frame_top = if large { 1.12 } else { 0.95 };
    body.box_mm(v3(-0.43, frame_top - 0.3, f + 0.4), v3(0.43, frame_top, s.rear - 0.15), rgb(44, 46, 50), metal);
    // Box body.
    let box_z0 = f + cab_len + 0.14;
    let box_top = s.height;
    let box_bottom = frame_top + 0.03;
    let panel = mat(0.35, 0.55, 0.0, kind::PLAIN);
    let alu = rgb(214, 218, 222);
    body.box_mm(v3(-hw, box_bottom, box_z0), v3(hw, box_top, s.rear - 0.02), alu, panel);
    // Corner posts, bottom rail and ribs.
    let rail = rgb(150, 156, 162);
    body.box_mm(v3(-hw - 0.012, box_bottom - 0.08, box_z0 - 0.012), v3(hw + 0.012, box_bottom + 0.08, s.rear - 0.008), rail, metal);
    body.box_mm(v3(-hw - 0.012, box_top - 0.1, box_z0 - 0.012), v3(hw + 0.012, box_top + 0.012, s.rear - 0.008), rail, metal);
    let mut z = box_z0 + 0.6;
    while z < s.rear - 0.3 {
        for sx in [-1.0f32, 1.0] {
            body.box_mm(v3(sx * hw - 0.014, box_bottom, z - 0.02), v3(sx * hw + 0.014, box_top, z + 0.02), rail, metal);
        }
        z += 0.62;
    }
    // Rear doors: centre seam, hinges bar.
    body.box_mm(v3(-0.012, box_bottom + 0.05, s.rear - 0.02), v3(0.012, box_top - 0.1, s.rear + 0.006), rail, metal);
    for sx in [-1.0f32, 1.0] {
        body.box_mm(v3(sx * 0.3 - 0.012, box_bottom + 0.3, s.rear - 0.02), v3(sx * 0.3 + 0.012, box_top - 0.3, s.rear + 0.012), rail, metal);
    }
    // Rear bumper with lamps.
    let rb_y = 0.72;
    body.box_mm(v3(-hw + 0.05, rb_y - 0.09, s.rear - 0.12), v3(hw - 0.05, rb_y + 0.09, s.rear), rgb(52, 54, 58), trim);
    for sx in [-1.0f32, 1.0] {
        lamp(body, v3(sx * (hw - 0.36), rb_y, s.rear + 0.012), v3(0.13, 0.06, 0.012), RED, CH_BRAKE);
        lamp(body, v3(sx * (hw - 0.14), rb_y, s.rear + 0.012), v3(0.07, 0.06, 0.012), AMBER, if sx < 0.0 { CH_TURN_L } else { CH_TURN_R });
        lamp(body, v3(sx * (hw - 0.6), rb_y, s.rear + 0.012), v3(0.07, 0.05, 0.012), LAMP_WHITE, CH_REVERSE);
        // Side marker / repeater on the cab.
        lamp(body, v3(sx * (cw + 0.01), belt - 0.25, f + 0.6), v3(0.012, 0.035, 0.06), AMBER, if sx < 0.0 { CH_TURN_L } else { CH_TURN_R });
        // Side under-run guards.
        let g0 = s.axles[0].z + s.wheel_r + 0.5;
        let g1 = s.axles[1].z - s.wheel_r - 0.35;
        for y in [0.5f32, 0.75] {
            body.box_mm(v3(sx * (hw - 0.04) - 0.025, y - 0.04, g0), v3(sx * (hw - 0.04) + 0.025, y + 0.04, g1), rgb(200, 204, 208), metal);
        }
        // Mud guards over the rear wheels.
        let r0 = s.axles[1].z - s.wheel_r - 0.2;
        let r1 = s.axles[s.axles.len() - 1].z + s.wheel_r + 0.2;
        body.box_mm(v3(sx * (hw - 0.3) - 0.3, 2.0 * s.wheel_r + 0.06, r0), v3(sx * (hw - 0.3) + 0.3, 2.0 * s.wheel_r + 0.1, r1), dark, trim);
    }
    // Fuel tank and battery box.
    let tz = s.axles[0].z + s.wheel_r + 1.2;
    body.frustum(&M4::from_rt(Quat::axis_angle(v3(1.0, 0.0, 0.0), 90.0 * DEG), v3(-(hw - 0.42), 0.68, tz)), 0.3, 0.3, 1.3, 12, rgb(186, 190, 196), metal, true);
    body.box_mm(v3(hw - 0.75, 0.45, tz), v3(hw - 0.1, 0.9, tz + 0.9), dark, trim);
    plate(body, v3(-0.5, rb_y + 0.24, s.rear + 0.004), 6, 0.22, 0.11, false);
    // Cab interior.
    let cab_floor = floor + 0.38;
    body.box_mm(v3(-cw + 0.05, cab_floor - 0.1, f + 0.3), v3(cw - 0.05, cab_floor, f + cab_len - 0.1), rgb(60, 62, 68), trim);
    dashboard(body, s, cw - 0.05, belt - 0.02, f + 0.28, 0.46);
    let cloth = rgb(64, 70, 92);
    seat(body, s.eye.x, cab_floor + 0.42, s.eye.z + 0.02, 0.25, cloth);
    seat(body, -s.eye.x, cab_floor + 0.42, s.eye.z + 0.02, 0.25, cloth);
    // Reversing-camera monitor on the dash (uses the centre "mirror" image).
    let mz = f + 0.28 + 0.46 + 0.006;
    let (mx, my) = (0.05, belt + 0.1);
    body.box_mm(v3(mx - 0.17, my - 0.11, mz - 0.03), v3(mx + 0.17, my + 0.11, mz - 0.004), TRIM, trim);
    mirror_face(body, v3(mx, my, mz), 0.155, 0.095, 3, 0.0);
}

fn build_bus(s: &Spec, body: &mut Mesh, glass: &mut Mesh) {
    let (f, r) = (s.front, s.rear);
    let hw = s.half_width() - 0.02;
    let (belt, roof, floor) = (1.32, 3.0, 0.36);
    let mut base = vec![
        st(f, floor + 0.2, belt - 0.3, belt - 0.2, hw - 0.14, hw - 0.18, 0, 0),
        st(f + 0.07, floor, belt - 0.12, belt - 0.02, hw - 0.02, hw - 0.06, 1, 0),
        st(f + 0.3, floor, belt, roof - 0.5, hw, hw - 0.06, 2, 1),
        st(f + 0.42, floor, belt, roof, hw, hw - 0.1, 0, 1),
    ];
    // Window bays with pillars.
    let mut z = f + 1.3;
    while z < r - 1.6 {
        base.push(st(z, floor, belt, roof, hw, hw - 0.1, 0, 0));
        base.push(st(z + 0.09, floor, belt, roof, hw, hw - 0.1, 0, 1));
        z += 1.42;
    }
    base.push(st(r - 0.5, floor, belt, roof, hw, hw - 0.1, 0, 0));
    base.push(st(r - 0.06, floor + 0.1, belt + 0.1, roof - 0.04, hw - 0.02, hw - 0.12, 0, 0));
    base.push(st(r, floor + 0.3, belt + 0.1, roof - 0.2, hw - 0.14, hw - 0.24, 0, 0));
    let sts = with_arches(&base, &axle_list(s));
    loft(&sts, 0.0, body, glass);
    let trim = mat(0.7, 0.0, 0.0, kind::PLAIN);
    let dark = rgb(40, 42, 46);
    // Coloured waist band.
    for sx in [-1.0f32, 1.0] {
        body.box_mm(v3(sx * hw - 0.006, belt - 0.42, f + 0.5), v3(sx * hw + 0.006, belt - 0.2, r - 0.3), rgb(40, 150, 96), mat(0.4, 0.2, 0.0, kind::PLAIN));
        lamp(body, v3(sx * (hw - 0.3), floor + 0.32, f - 0.004), v3(0.16, 0.07, 0.02), LAMP_WHITE, CH_HEAD);
        lamp(body, v3(sx * (hw - 0.07), floor + 0.32, f + 0.02), v3(0.05, 0.07, 0.04), AMBER, if sx < 0.0 { CH_TURN_L } else { CH_TURN_R });
        lamp(body, v3(sx * (hw - 0.32), belt - 0.1, r + 0.004), v3(0.1, 0.13, 0.014), RED, CH_BRAKE);
        lamp(body, v3(sx * (hw - 0.52), belt - 0.1, r + 0.004), v3(0.06, 0.1, 0.014), AMBER, if sx < 0.0 { CH_TURN_L } else { CH_TURN_R });
        lamp(body, v3(sx * (hw - 0.7), belt - 0.1, r + 0.004), v3(0.05, 0.08, 0.014), LAMP_WHITE, CH_REVERSE);
        lamp(body, v3(sx * (hw + 0.004), belt - 0.55, f + 1.0), v3(0.012, 0.035, 0.06), AMBER, if sx < 0.0 { CH_TURN_L } else { CH_TURN_R });
        let mp = s.mirrors[if sx < 0.0 { 1 } else { 2 }];
        let arm_x0 = (sx * hw).min(mp.x);
        let arm_x1 = (sx * hw).max(mp.x);
        body.box_mm(v3(arm_x0, mp.y + 0.2, mp.z + 0.04), v3(arm_x1, mp.y + 0.24, mp.z + 0.08), dark, trim);
        side_mirror(body, v3(mp.x, mp.y, mp.z + 0.1), sx, 0.1, 0.2, 0.07, if sx < 0.0 { 1 } else { 2 }, false);
    }
    // Doors on the left side (kerb side in Japan).
    for dz in [f + 0.55, f + 5.2] {
        body.quad(v3(-hw - 0.006, floor + 0.1, dz + 0.95), v3(-hw - 0.006, floor + 0.1, dz), v3(-hw - 0.006, roof - 0.5, dz), v3(-hw - 0.006, roof - 0.5, dz + 0.95), rgb(46, 52, 60), mat(0.25, 0.2, 0.0, kind::PLAIN));
    }
    // Destination display.
    body.box_mm(v3(-0.75, roof - 0.42, f + 0.3), v3(0.75, roof - 0.12, f + 0.38), rgb(20, 22, 26), trim);
    lamp(body, v3(0.0, roof - 0.27, f + 0.296), v3(0.66, 0.1, 0.006), rgb(255, 176, 60), CH_DASH);
    plate(body, v3(0.0, floor + 0.3, f - 0.004), 6, 0.22, 0.11, true);
    plate(body, v3(0.0, floor + 0.5, r + 0.004), 6, 0.22, 0.11, false);
    // Interior: floor, dash, driver seat and passenger rows.
    let fl = floor + 0.42;
    body.box_mm(v3(-hw + 0.05, fl - 0.1, f + 0.3), v3(hw - 0.05, fl, r - 0.2), rgb(70, 74, 82), trim);
    dashboard(body, s, hw - 0.4, belt - 0.02, f + 0.2, 0.42);
    seat(body, s.eye.x, fl + 0.5, s.eye.z + 0.05, 0.26, rgb(40, 44, 60));
    let cloth = rgb(58, 92, 150);
    let mut z = f + 2.3;
    while z < r - 1.2 {
        seat(body, -0.72, fl + 0.42, z, 0.4, cloth);
        seat(body, 0.72, fl + 0.42, z, 0.4, cloth);
        z += 0.82;
    }
    // Interior mirror above the driver.
    let mx = s.eye.x - 0.45;
    let (my, mz) = (roof - 0.42, s.eye.z - 0.82);
    side_mirror(body, v3(mx, my, mz), 0.0, 0.16, 0.06, 0.03, 0, false);
}

/// Plain stand-in for the helicopter until its model has loaded.
fn build_heli(s: &Spec, body: &mut Mesh, glass: &mut Mesh) {
    let (f, r) = (s.front, s.rear);
    let hw = s.half_width() * 0.62;
    let base = [
        st(f, 1.5, 1.9, 2.1, 0.5, 0.4, 0, 0),
        st(f + 0.5, 0.95, 1.7, 2.6, hw * 0.92, hw * 0.7, 1, 1),
        st(f + 1.5, 0.75, 1.75, 3.0, hw, hw * 0.74, 0, 1),
        st(f + 2.6, 0.7, 1.8, 3.1, hw, hw * 0.76, 0, 0),
        st(r - 3.6, 0.7, 1.8, 3.1, hw, hw * 0.76, 0, 0),
        st(r - 1.4, 1.2, 2.0, 3.2, hw * 0.95, hw * 0.7, 0, 0),
        st(r, 2.0, 2.6, 3.2, hw * 0.6, hw * 0.45, 0, 0),
    ];
    loft(&base, 0.0, body, glass);
    let paint = mat(0.6, 0.0, 0.0, kind::PAINT);
    let trim = mat(0.7, 0.0, 0.0, kind::PLAIN);
    if let Some(air) = &s.air {
        // Rotor pylons.
        for (p, _, _, _) in air.rotors {
            let w = if p.z < 0.0 { 0.55 } else { 0.42 };
            body.box_mm(v3(-w, 2.9, p.z - 1.3), v3(w, p.y - 0.15, p.z + 1.3), WHITE, paint);
        }
    }
    // Side pods and landing gear.
    for sx in [-1.0f32, 1.0] {
        body.box_mm(v3(sx * hw - 0.2, 0.75, f + 3.4), v3(sx * hw + 0.72, 1.55, r - 3.2), WHITE, paint);
        for a in &s.axles {
            let x = sx * a.track * 0.5;
            body.box_mm(v3(x - 0.05, s.wheel_r, a.z - 0.05), v3(x + 0.05, 0.9, a.z + 0.05), TRIM, trim);
            let ax = M4::from_basis(v3(0.0, 0.0, 1.0), v3(1.0, 0.0, 0.0), v3(0.0, 1.0, 0.0), v3(x - 0.1, s.wheel_r, a.z));
            body.frustum(&ax, s.wheel_r, s.wheel_r, 0.2, 14, rgb(30, 30, 32), mat(0.92, 0.0, 0.0, kind::TYRE), true);
        }
        lamp(body, v3(sx * (hw + 0.72), 1.3, f + 4.0), v3(0.02, 0.03, 0.05), if sx < 0.0 { RED } else { rgb(40, 230, 90) }, CH_DASH);
    }
}

/// Three-blade rotor in a frame whose +Y axis is the shaft.
fn build_rotor(s: &Spec) -> Mesh {
    let mut m = Mesh::new();
    let r = s.air.map_or(9.0, |a| a.rotor_r);
    let dark = rgb(34, 35, 38);
    let mt = mat(0.6, 0.2, 0.0, kind::PLAIN);
    m.frustum(&M4::translate(v3(0.0, -0.35, 0.0)), 0.32, 0.26, 0.55, 12, rgb(70, 72, 76), mt, true);
    for k in 0..3 {
        let q = Quat::axis_angle(V3::UP, k as f32 * TAU / 3.0);
        m.boxm(&M4::from_rt(q, q.rot(v3(r * 0.5 + 0.3, 0.02, 0.0))), v3(r * 0.5 - 0.3, 0.025, 0.4), dark, mt);
    }
    m
}

fn build_wheel(s: &Spec) -> Mesh {
    let mut m = Mesh::new();
    let (r, w) = (s.wheel_r, s.wheel_w);
    let rim_r = r * if s.class == Class::Car { 0.62 } else { 0.56 };
    let tyre = rgb(30, 30, 32);
    let mt = mat(0.92, 0.0, 0.0, kind::TYRE);
    // Lathe around the X axis: local frame where +Y of the frustum maps to +X.
    let ax = M4::from_basis(v3(0.0, 0.0, 1.0), v3(1.0, 0.0, 0.0), v3(0.0, 1.0, 0.0), V3::ZERO);
    let h = w * 0.5;
    let sh = w * 0.14;
    let segs = 20;
    m.frustum(&ax.mul(&M4::translate(v3(0.0, -h, 0.0))), r * 0.94, r, sh, segs, tyre, mt, false);
    m.frustum(&ax.mul(&M4::translate(v3(0.0, -h + sh, 0.0))), r, r, w - 2.0 * sh, segs, tyre, mt, false);
    m.frustum(&ax.mul(&M4::translate(v3(0.0, h - sh, 0.0))), r, r * 0.94, sh, segs, tyre, mt, false);
    // Side walls.
    let wall = |m: &mut Mesh, x: f32, out: f32| {
        let base = m.v.len() as u32;
        for k in 0..=segs {
            let a = k as f32 / segs as f32 * TAU;
            let (sn, cs) = a.sin_cos();
            m.vert(v3(x, cs * rim_r, sn * rim_r), v3(out, 0.0, 0.0), tyre, mt);
            m.vert(v3(x, cs * r * 0.94, sn * r * 0.94), v3(out, 0.0, 0.0), tyre, mt);
        }
        for k in 0..segs {
            let i = base + k * 2;
            if out > 0.0 {
                m.i.extend_from_slice(&[i, i + 1, i + 3, i, i + 3, i + 2]);
            } else {
                m.i.extend_from_slice(&[i, i + 3, i + 1, i, i + 2, i + 3]);
            }
        }
    };
    wall(&mut m, h, 1.0);
    wall(&mut m, -h, -1.0);
    // Rim face (outer side = +X), recessed, with spokes.
    let silver = rgb(196, 200, 206);
    let dark = rgb(54, 56, 60);
    let rim_mt = mat(0.3, 0.85, 0.0, kind::PLAIN);
    let xf = h - w * 0.16;
    let n = 10;
    for k in 0..n {
        let a0 = k as f32 / n as f32 * TAU;
        let a1 = (k + 1) as f32 / n as f32 * TAU;
        let col = if k % 2 == 0 { silver } else { dark };
        let xx = if k % 2 == 0 { xf } else { xf - 0.025 };
        let p = |a: f32, rr: f32| v3(xx, a.cos() * rr, a.sin() * rr);
        m.tri(v3(xf + 0.012, 0.0, 0.0), p(a1, rim_r), p(a0, rim_r), col, rim_mt);
    }
    // Rim barrel (inner cylinder) so the wheel looks solid from the side.
    m.frustum(&ax.mul(&M4::translate(v3(0.0, xf - 0.03, 0.0))), rim_r, rim_r, h - xf + 0.03, segs, silver, rim_mt, false);
    // Hub cap.
    m.frustum(&ax.mul(&M4::translate(v3(0.0, xf, 0.0))), rim_r * 0.26, rim_r * 0.2, 0.03, 10, dark, rim_mt, true);
    // Inner side disc.
    m.disc(&M4::from_basis(v3(0.0, 0.0, -1.0), v3(-1.0, 0.0, 0.0), v3(0.0, 1.0, 0.0), V3::ZERO), rim_r, h * 0.6, 12, dark, mat(0.9, 0.0, 0.0, kind::PLAIN));
    m
}

/// Steering wheel in a local frame whose +Y axis is the column axis (towards the driver).
fn build_steering(s: &Spec) -> Mesh {
    let mut m = Mesh::new();
    let r = s.steer_r;
    let col = rgb(96, 98, 106);
    let mt = mat(0.75, 0.0, 0.0, kind::PLAIN);
    let segs = 24;
    let tube = 0.017;
    // Torus rim.
    let ts = 8;
    let base = m.v.len() as u32;
    for i in 0..=segs {
        let a = i as f32 / segs as f32 * TAU;
        let (sa, ca) = a.sin_cos();
        for j in 0..=ts {
            let b = j as f32 / ts as f32 * TAU;
            let (sb, cb) = b.sin_cos();
            let n = v3(ca * cb, sb, sa * cb);
            let p = v3(ca * r, 0.0, sa * r) + n * tube;
            m.vert(p, n, col, mt);
        }
    }
    for i in 0..segs {
        for j in 0..ts {
            let a = base + i * (ts + 1) + j;
            let b = a + ts + 1;
            m.i.extend_from_slice(&[a, a + 1, b + 1, a, b + 1, b]);
        }
    }
    // Spokes (T shape) and hub with a marker so rotation is visible.
    m.box_mm(v3(-r, -0.012, -0.022), v3(r, 0.012, 0.022), col, mt);
    m.box_mm(v3(-0.022, -0.012, 0.0), v3(0.022, 0.012, r), col, mt);
    m.frustum(&M4::translate(v3(0.0, -0.03, 0.0)), 0.055, 0.05, 0.05, 12, rgb(120, 122, 130), mt, true);
    m.box_mm(v3(-0.012, -0.02, -r - 0.004), v3(0.012, 0.02, -r + 0.03), rgb(220, 60, 50), mt);
    m
}

pub fn build_vehicle(s: &Spec) -> VehicleMesh {
    let mut body = Mesh::new();
    let mut glass = Mesh::new();
    match s.body {
        Body::Hatch => build_hatch(s, &mut body, &mut glass),
        Body::Kei => build_kei(s, &mut body, &mut glass),
        Body::TruckMid => build_truck(s, &mut body, &mut glass, false),
        Body::TruckLarge => build_truck(s, &mut body, &mut glass, true),
        Body::Bus => build_bus(s, &mut body, &mut glass),
        Body::Heli => build_heli(s, &mut body, &mut glass),
    }
    body.smooth(38.0);
    glass.smooth(38.0);
    // Shift so the mesh origin is the centre of mass.
    body.offset(-s.com);
    glass.offset(-s.com);
    let wheel = if s.class == Class::Air { build_rotor(s) } else { build_wheel(s) };
    VehicleMesh { body, glass, wheel, steering: build_steering(s) }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn specs_are_sane() {
        for s in specs() {
            assert!((s.rear - s.front - s.len).abs() < 0.02, "{} length", s.key);
            assert!(s.max_steer > 0.4 && s.max_steer < 0.95, "{} steer {}", s.key, s.max_steer);
            let total: f32 = s.axles.iter().map(|a| a.brake).sum();
            assert!((total - 1.0).abs() < 1e-3);
            assert!(s.class == Class::Air || s.axles.iter().any(|a| a.drive));
            let m = build_vehicle(&s);
            assert!(m.body.v.len() > 500 && m.glass.v.len() > 20);
            for mesh in [&m.body, &m.glass, &m.wheel, &m.steering] {
                assert!(mesh.i.iter().all(|&i| (i as usize) < mesh.v.len()));
                for v in &mesh.v {
                    let l = (v.nrm[0] * v.nrm[0] + v.nrm[1] * v.nrm[1] + v.nrm[2] * v.nrm[2]).sqrt();
                    assert!((l - 1.0).abs() < 1e-2);
                }
            }
            eprintln!("{}: turn radius {:.2} m, steer {:.1} deg", s.key, s.turn_radius(), s.max_steer / DEG);
        }
    }
}
