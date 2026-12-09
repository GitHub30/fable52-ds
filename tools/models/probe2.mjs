// usage: node probe2.mjs <file.glb> x0 x1 y0 y1 z0 z1 — histogram along z of the vertices inside a box (design axes, before the origin shift).
import fs from 'node:fs';
import { readGlb, point } from './glb.mjs';
const [file, ...b] = process.argv.slice(2);
const [x0, x1, y0, y1, z0, z1] = b.map(Number);
const glb = readGlb(new Uint8Array(fs.readFileSync(file)));
const j = glb.json;
const bins = new Map();
const mm = { min: [9, 9, 9], max: [-9, -9, -9] };
for (let ni = 0; ni < j.nodes.length; ni++) {
  const node = j.nodes[ni];
  if (node.mesh === undefined || /^Wheel/.test(node.name || '')) continue;
  for (const p of j.meshes[node.mesh].primitives) {
    const pos = glb.accessor(p.attributes.POSITION);
    for (let i = 0; i < pos.length; i += 3) {
      const q = point(glb.world[ni], [pos[i], pos[i + 1], pos[i + 2]]);
      const d = [-q[0], q[1], -q[2]];
      if (d[0] < x0 || d[0] > x1 || d[1] < y0 || d[1] > y1 || d[2] < z0 || d[2] > z1) continue;
      const k = `${(Math.round(d[2] * 20) / 20).toFixed(2)} y${(Math.round(d[1] * 20) / 20).toFixed(2)}`;
      bins.set(k, (bins.get(k) || 0) + 1);
      for (let c = 0; c < 3; c++) { mm.min[c] = Math.min(mm.min[c], d[c]); mm.max[c] = Math.max(mm.max[c], d[c]); }
    }
  }
}
console.log(mm.min.map((v) => v.toFixed(3)), mm.max.map((v) => v.toFixed(3)));
console.log([...bins].sort().map(([k, n]) => `${k}:${n}`).join('  '));
