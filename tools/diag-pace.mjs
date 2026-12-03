// tools/diag-pace.mjs — DIAGNOSTIC (not part of the game). Answers: why
// can't the AI catch a fast human? Measures per-car lap times, average
// speed, top speed, nitro time, drift boosts, time spent at the corner
// limit, and the gap evolution lap by lap — at player skills 1.0 / 1.15 /
// 1.25 / 1.40, and with the AI given a free (unlimited) chase boost.
// Run: node tools/diag-pace.mjs
import { buildTrack, trackCurvatureAt, cornerSpeedLimit } from '../game/src/track.js';
import { RaceState } from '../game/src/race.js';
import { aiInput, DIFFICULTY } from '../game/src/ai.js';

const track = buildTrack();
console.log(`track total=${track.total.toFixed(0)} px`);
// Corner share: fraction of the lap where the corner limit is below baseMax.
let cornerLen = 0;
for (let s = 0; s < track.total; s += 10) {
  if (cornerSpeedLimit(track, s, 9999) < 380) cornerLen += 10;
}
console.log(`corner-limited share of lap (limit<380): ${(100 * cornerLen / track.total).toFixed(0)}%`);
// Slowest corner limit and where.
let minL = 9999, minS = 0;
for (let s = 0; s < track.total; s += 10) {
  const l = cornerSpeedLimit(track, s, 9999);
  if (l < minL) { minL = l; minS = s; }
}
console.log(`slowest corner limit=${minL.toFixed(0)} px/s at s=${minS}`);

function runRace(label, diff, playerSkill, freeBoost) {
  const race = new RaceState(track, diff);
  race.player.skill = playerSkill;
  const D = DIFFICULTY[diff];
  let steps = 0;
  // per-car telemetry
  const tel = new Map();
  for (const c of race.cars) tel.set(c, { topV: 0, nitroT: 0, driftBoosts: 0, cornerT: 0, sumV: 0, n: 0, pads: 0 });
  let gapLog = [];
  while (steps < 30 * 400 && race.phase !== 'finished') {
    const dt = 1 / 30;
    const input = race.phase === 'racing' ? aiInput(race.player, race, dt) : { throttle: 0, brake: 0, steer: 0, nitro: false };
    race.update(dt, input);
    if (race.phase === 'racing') {
      for (const c of race.cars) {
        const t = tel.get(c);
        t.topV = Math.max(t.topV, c.v);
        if (c.nitroActive) t.nitroT += dt;
        if (c.driftBoostFired) t.driftBoosts++;
        const lim = cornerSpeedLimit(track, c.s, 9999);
        if (lim < 380) t.cornerT += dt;
        t.sumV += c.v; t.n += 1;
      }
      if (steps % 30 === 0) {
        const best = [...race.cars].filter((c) => !c.isPlayer).sort((a, b) => b.progress - a.progress)[0];
        gapLog.push(((best.progress - race.player.progress) / Math.max(140, race.player.v)).toFixed(1));
      }
    }
    steps++;
  }
  const r = race.results;
  const p = race.player;
  const pt = tel.get(p);
  const bestAi = [...race.cars].filter((c) => !c.isPlayer).sort((a, b) => (a.bestLap ?? 999) - (b.bestLap ?? 999))[0];
  const bt = tel.get(bestAi);
  console.log(`\n[${label}] player P${r ? r.position : 'DNF'} total=${r ? r.totalTime.toFixed(1) : '-'}s laps=${r ? r.lapTimes.map((t) => t.toFixed(1)).join('/') : '-'} best=${r && r.bestLap ? r.bestLap.toFixed(1) : '-'}`);
  console.log(`  PLAYER avgV=${(pt.sumV / pt.n).toFixed(0)} topV=${pt.topV.toFixed(0)} nitro=${pt.nitroT.toFixed(1)}s driftBoosts=${pt.driftBoosts} cornerTime=${pt.cornerT.toFixed(1)}s pads=${p.padsHit} offTrack=${p.offTrackTime.toFixed(1)}s`);
  console.log(`  BEST-AI(${bestAi.name}) bestLap=${bestAi.bestLap ? bestAi.bestLap.toFixed(1) : '-'} avgV=${(bt.sumV / bt.n).toFixed(0)} topV=${bt.topV.toFixed(0)} nitro=${bt.nitroT.toFixed(1)}s driftBoosts=${bt.driftBoosts} cornerTime=${bt.cornerT.toFixed(1)}s pads=${bestAi.padsHit} chaseBoost~${bestAi.chaseBoost.toFixed(2)}`);
  for (const c of race.cars) {
    if (c.isPlayer) continue;
    console.log(`    AI ${c.name}: bestLap=${c.bestLap ? c.bestLap.toFixed(1) : '-'} total=${c.finishTime ? c.finishTime.toFixed(1) : '-'} avgV=${(tel.get(c).sumV / tel.get(c).n).toFixed(0)} topV=${tel.get(c).topV.toFixed(0)}`);
  }
  console.log(`  gap(bestAI-player, s, 1Hz): ${gapLog.join(' ')}`);
  return race;
}

console.log('--- pro: player skill sweep ---');
runRace('pro skill=1.00', 'pro', 1.0);
runRace('pro skill=1.15', 'pro', 1.15);
runRace('pro skill=1.25', 'pro', 1.25);
runRace('pro skill=1.40', 'pro', 1.40);
console.log('--- legend: player skill sweep ---');
runRace('legend skill=1.25', 'legend', 1.25);
runRace('legend skill=1.40', 'legend', 1.40);
