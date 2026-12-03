// tools/diag-human.mjs — simulate a SKILLED KEYBOARD human: binary steer
// (full left/right toward the ideal line, like arrow keys), throttle always
// on, nitro on straights whenever the meter allows. This is what the AUTO
// brain probes miss: binary steer trips the drift threshold constantly.
// Run: node tools/diag-human.mjs
import { buildTrack, trackCurvatureAt, idealLineAt } from '../game/src/track.js';
import { RaceState } from '../game/src/race.js';

const track = buildTrack();

function runRace(label, diff) {
  const race = new RaceState(track, diff);
  let steps = 0;
  let driftBoosts = 0;
  let nitroT = 0;
  let sumV = 0, nV = 0, topV = 0, driftT = 0;
  while (steps < 30 * 400 && race.phase !== 'finished') {
    const dt = 1 / 30;
    let input = { throttle: 0, brake: 0, steer: 0, nitro: false };
    if (race.phase === 'racing') {
      const p = race.player;
      const line = idealLineAt(track, p.s + 70);
      const err = line - p.d;
      const steer = err > 6 ? 1 : err < -6 ? -1 : 0;
      const straight = Math.abs(trackCurvatureAt(track, p.s + 150)) < 0.0012;
      input = { throttle: 1, brake: 0, steer, nitro: straight && p.nitro > 1 && p.v > 200 };
      if (p.driftBoostFired) driftBoosts++;
      if (p.nitroActive) nitroT += dt;
      if (p.driftBoostT > 0) driftT += dt;
      sumV += p.v; nV++; topV = Math.max(topV, p.v);
    }
    race.update(dt, input);
    steps++;
  }
  const r = race.results;
  const bestAi = [...race.cars].filter((c) => !c.isPlayer).sort((a, b) => (a.bestLap ?? 999) - (b.bestLap ?? 999))[0];
  const gapEnd = r ? (([...race.cars].filter((c) => !c.isPlayer).sort((a, b) => b.progress - a.progress)[0].progress - race.player.progress) / Math.max(140, race.player.v)).toFixed(1) : '-';
  console.log(`[${label}] player P${r ? r.position : 'DNF'} total=${r ? r.totalTime.toFixed(1) : '-'} laps=${r ? r.lapTimes.map((t) => t.toFixed(1)).join('/') : '-'} best=${r && r.bestLap ? r.bestLap.toFixed(1) : '-'} driftBoosts=${driftBoosts} driftT=${driftT.toFixed(1)}s nitro=${nitroT.toFixed(1)}s avgV=${(sumV/nV).toFixed(0)} topV=${topV.toFixed(0)} pads=${race.player.padsHit} offTrack=${race.player.offTrackTime.toFixed(1)}s contacts=${race.player.contacts}`);
  console.log(`   bestAI ${bestAi.name}: bestLap=${bestAi.bestLap ? bestAi.bestLap.toFixed(1) : '-'} gapEnd=${gapEnd}s`);
  return race;
}

console.log('--- skilled keyboard human (pro) ---');
runRace('keyboard pro', 'pro');
console.log('--- skilled keyboard human (legend) ---');
runRace('keyboard legend', 'legend');
console.log('--- skilled keyboard human (rookie) ---');
runRace('keyboard rookie', 'rookie');
