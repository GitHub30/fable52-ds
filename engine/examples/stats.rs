use engine::game::Game;
fn main() {
    let g = Game::new();
    println!("verts {} indices {} meshes {}", g.verts.len(), g.indices.len(), g.mesh_table.len() / 4);
    for (i, m) in g.mesh_table.chunks(4).enumerate() {
        println!("mesh {i}: first {} count {} base {}", m[0], m[1], m[2]);
    }
    println!("insts {} draws {}", g.inst.len() / 28, g.draws.len() / 4);
    println!("meta {} bytes", g.meta.len());
    println!("{}", &g.meta[..600.min(g.meta.len())]);
}
