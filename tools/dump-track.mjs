// tools/dump-track.mjs — dump sampled track points as JSON so the PIL
// asset script can prove its spline matches the game's spline exactly.
import { buildTrack } from '../game/src/track.js';
import { writeFileSync } from 'node:fs';
const t = buildTrack();
const pts = [];
for (let i = 0; i < t.count; i += 12) pts.push([+t.xs[i].toFixed(2), +t.ys[i].toFixed(2)]);
writeFileSync(new URL('./track-points.json', import.meta.url), JSON.stringify({ total: t.total, points: pts }));
console.log('wrote', pts.length, 'points, total', t.total.toFixed(1));
