// usage: node probe.mjs <file.glb> <xmin> [ymin] — bounding boxes of what sticks out sideways (door mirrors).
import fs from 'node:fs';
import { readGlb, point } from './glb.mjs';
const [file, xmin, ymin = '0'] = process.argv.slice(2);
const glb = readGlb(new Uint8Array(fs.readFileSync(file)));
const j = glb.json;
const box = { L: null, R: null };
const cab = [];
for (let ni = 0; ni < j.nodes.length; ni++) {
  const node = j.nodes[ni];
  if (node.mesh === undefined || /^Wheel/.test(node.name || '')) continue;
  for (const p of j.meshes[node.mesh].primitives) {
    const pos = glb.accessor(p.attributes.POSITION);
    const mat = j.materials[p.material].name;
    for (let i = 0; i < pos.length; i += 3) {
      const q = point(glb.world[ni], [pos[i], pos[i + 1], pos[i + 2]]);
      const d = [-q[0], q[1], -q[2]];
      if (Math.abs(d[0]) > +xmin && d[1] > +ymin) {
        const k = d[0] < 0 ? 'L' : 'R';
        box[k] ??= { min: [9, 9, 9], max: [-9, -9, -9], mats: new Set() };
        for (let c = 0; c < 3; c++) { box[k].min[c] = Math.min(box[k].min[c], d[c]); box[k].max[c] = Math.max(box[k].max[c], d[c]); }
        box[k].mats.add(mat);
      }
    }
  }
}
for (const k of ['L', 'R']) if (box[k]) console.log(k, box[k].min.map((v) => v.toFixed(3)), box[k].max.map((v) => v.toFixed(3)), [...box[k].mats]);
