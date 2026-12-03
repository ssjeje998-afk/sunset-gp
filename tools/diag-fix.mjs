// tools/diag-fix.mjs — isolate the pad/line bottleneck in the PROBE ONLY
// (game code untouched). Baseline vs AI lineOffset=0 (AI follows the ideal
// line exactly like the player, so it should hit the same nitro pads).
// Run: node tools/diag-fix.mjs
import { buildTrack } from '../game/src/track.js';
import { RaceState } from '../game/src/race.js';
import { aiInput } from '../game/src/ai.js';

const track = buildTrack();

function runRace(label, diff, playerSkill, line0) {
  const race = new RaceState(track, diff);
  race.player.skill = playerSkill;
  if (line0) for (const c of race.cars) if (!c.isPlayer) c.lineOffset = 0;
  let steps = 0;
  const tel = new Map();
  for (const c of race.cars) tel.set(c, { topV: 0, nitroT: 0, sumV: 0, n: 0 });
  while (steps < 30 * 400 && race.phase !== 'finished') {
    const dt = 1 / 30;
    const input = race.phase === 'racing' ? aiInput(race.player, race, dt) : { throttle: 0, brake: 0, steer: 0, nitro: false };
    race.update(dt, input);
    if (race.phase === 'racing') {
      for (const c of race.cars) {
        const t = tel.get(c);
        t.topV = Math.max(t.topV, c.v);
        if (c.nitroActive) t.nitroT += dt;
        t.sumV += c.v; t.n += 1;
      }
    }
    steps++;
  }
  const r = race.results;
  const bestAi = [...race.cars].filter((c) => !c.isPlayer).sort((a, b) => (a.bestLap ?? 999) - (b.bestLap ?? 999))[0];
  const bt = tel.get(bestAi);
  const pt = tel.get(race.player);
  const gapEnd = r ? (([...race.cars].filter((c) => !c.isPlayer).sort((a, b) => b.progress - a.progress)[0].progress - race.player.progress) / Math.max(140, race.player.v)).toFixed(1) : '-';
  console.log(`[${label}] player P${r ? r.position : 'DNF'} total=${r ? r.totalTime.toFixed(1) : '-'} best=${r && r.bestLap ? r.bestLap.toFixed(1) : '-'} avgV=${(pt.sumV / pt.n).toFixed(0)} nitro=${pt.nitroT.toFixed(1)}s pads=${race.player.padsHit}`);
  console.log(`   bestAI ${bestAi.name}: bestLap=${bestAi.bestLap ? bestAi.bestLap.toFixed(1) : '-'} avgV=${(bt.sumV / bt.n).toFixed(0)} topV=${bt.topV.toFixed(0)} nitro=${bt.nitroT.toFixed(1)}s pads=${bestAi.padsHit} chase~${bestAi.chaseBoost.toFixed(2)} gapEnd=${gapEnd}s`);
  return race;
}

console.log('--- baseline (pro, player skill 1.25) ---');
runRace('baseline', 'pro', 1.25, false);
console.log('--- AI lineOffset=0 (ideal line, same pads as player) ---');
runRace('line0', 'pro', 1.25, true);
console.log('--- baseline (pro, player skill 1.40) ---');
runRace('baseline', 'pro', 1.40, false);
console.log('--- AI lineOffset=0 (pro, player skill 1.40) ---');
runRace('line0', 'pro', 1.40, true);
